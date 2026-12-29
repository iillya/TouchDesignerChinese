"""Read-only inspection of TouchDesigner PE interfaces; no third-party packages."""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True

import argparse
import bisect
import hashlib
import json
import re
import struct
from pathlib import Path


class PE:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        if self.data[:2] != b'MZ':
            raise ValueError('Not a PE image')
        nt = self.u32(0x3c)
        if self.data[nt:nt + 4] != b'PE\0\0':
            raise ValueError('Invalid PE signature')
        self.machine, count = struct.unpack_from('<HH', self.data, nt + 4)
        optional_size = self.u16(nt + 20)
        optional = nt + 24
        if self.u16(optional) != 0x20b:
            raise ValueError('Requires a PE32+ image')
        self.base = self.u64(optional + 24)
        self.image_size = self.u32(optional + 56)
        self.directories = [struct.unpack_from('<II', self.data, optional + 112 + i * 8)
                            for i in range(min(16, self.u32(optional + 108)))]
        self.sections = []
        for i in range(count):
            offset = optional + optional_size + 40 * i
            name = self.data[offset:offset + 8].rstrip(b'\0').decode('ascii')
            virtual_size, rva, size, raw = struct.unpack_from('<IIII', self.data, offset + 8)
            self.sections.append(dict(name=name, rva=rva, virtual_size=virtual_size,
                                      size=size, raw=raw))
        self.functions = []
        if len(self.directories) > 3:
            rva, size = self.directories[3]
            if rva:
                offset = self.offset(rva)
                self.functions = [struct.unpack_from('<III', self.data, offset + i)
                                  for i in range(0, size - 11, 12)]
        self.starts = [f[0] for f in self.functions]

    def u16(self, offset):
        return struct.unpack_from('<H', self.data, offset)[0]

    def u32(self, offset):
        return struct.unpack_from('<I', self.data, offset)[0]

    def u64(self, offset):
        return struct.unpack_from('<Q', self.data, offset)[0]

    def offset(self, rva):
        for section in self.sections:
            if section['rva'] <= rva < section['rva'] + section['size']:
                return section['raw'] + rva - section['rva']
        raise ValueError(f'RVA outside file-backed sections: {rva:x}')

    def rva(self, offset):
        for section in self.sections:
            if section['raw'] <= offset < section['raw'] + section['size']:
                return section['rva'] + offset - section['raw']
        raise ValueError('Offset outside sections')

    def string(self, rva):
        start = self.offset(rva)
        end = self.data.index(b'\0', start, start + 8192)
        return self.data[start:end].decode('ascii', errors='replace')

    def containing_function(self, rva):
        index = bisect.bisect_right(self.starts, rva) - 1
        if index >= 0 and self.functions[index][0] <= rva < self.functions[index][1]:
            return self.functions[index]
        return None

    def exports(self):
        rva, _ = self.directories[0]
        if not rva:
            return []
        offset = self.offset(rva)
        _, count, addresses, names, ordinals = struct.unpack_from('<IIIII', self.data, offset + 20)
        result = []
        for i in range(count):
            name = self.string(self.u32(self.offset(names) + i * 4))
            ordinal = self.u16(self.offset(ordinals) + i * 2)
            address = self.u32(self.offset(addresses) + ordinal * 4)
            result.append(dict(name=name, rva=address))
        return result

    def imports(self):
        rva, _ = self.directories[1]
        if not rva:
            return {}
        result = {}
        offset = self.offset(rva)
        while True:
            original, _, _, name, thunk = struct.unpack_from('<IIIII', self.data, offset)
            if not name:
                break
            values = []
            entry = self.offset(original or thunk)
            while self.u64(entry):
                value = self.u64(entry)
                values.append(dict(name=f'#{value & 0xffff}' if value >> 63
                                   else self.string(value + 2),
                                   iat_rva=thunk + 8 * len(values)))
                entry += 8
            result[self.string(name)] = values
            offset += 20
        return result

    def strings(self, pattern):
        regex = re.compile(pattern, re.I)
        return [dict(text=m.group()[:-1].decode('ascii'), rva=self.rva(m.start()))
                for m in re.finditer(rb'[\x20-\x7e]{5,}\x00', self.data)
                if regex.search(m.group()[:-1].decode('ascii'))]

    def vtables(self, class_pattern, max_methods=200):
        """Resolve MSVC x64 RTTI names and complete-object vtables by structure."""
        result = []
        names = self.strings(class_pattern)
        rdata = next(s for s in self.sections if s['name'] == '.rdata')
        for name in names:
            if not name['text'].startswith('.?AV'):
                continue
            descriptor = name['rva'] - 16
            for match in re.finditer(re.escape(struct.pack('<I', descriptor)), self.data):
                col = match.start() - 12
                if col < 0 or self.u32(col) != 1:
                    continue
                try:
                    col_rva = self.rva(col)
                except ValueError:
                    continue
                if self.u32(col + 20) != col_rva:
                    continue
                col_pointer = struct.pack('<Q', self.base + col_rva)
                for pointer in re.finditer(re.escape(col_pointer),
                                           self.data[rdata['raw']:rdata['raw'] + rdata['size']]):
                    table = rdata['raw'] + pointer.start() + 8
                    methods = []
                    for slot in range(max_methods):
                        method = self.u64(table + slot * 8) - self.base
                        function = self.containing_function(method)
                        if function is None:
                            # Leaf functions can omit unwind records.
                            text = next(s for s in self.sections if s['name'] == '.text')
                            if not text['rva'] <= method < text['rva'] + text['size']:
                                break
                        methods.append(dict(slot=slot, rva=method, function=function))
                    result.append(dict(name=name['text'], this_offset=self.u32(col + 4),
                                       rva=self.rva(table), methods=methods))
        return result

    def rip_references(self, targets):
        """Candidates only: raw byte matches must be verified by disassembly."""
        result = []
        text = next(s for s in self.sections if s['name'] == '.text')
        code = self.data[text['raw']:text['raw'] + text['size']]
        for match in re.finditer(rb'[\x48-\x4f][\x8b\x8d][\x05\x0d\x15\x1d\x25\x2d\x35\x3d]', code):
            offset = match.start()
            if offset + 7 > len(code):
                continue
            rva = text['rva'] + offset
            target = rva + 7 + struct.unpack_from('<i', code, offset + 3)[0]
            if target in targets:
                result.append(dict(instruction_rva=rva, target_rva=target,
                                   function=self.containing_function(rva)))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--strings', default=r'Slug|UT_Font|OPUI_.*Text|UI_.*Font|text render|font render')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--vtables', default=r'^\.\?AV(UI_TextMultiSlugView|UI_InputFieldSlugView|GX_SlugText|GX_SlugFont|TextView)')
    args = parser.parse_args()
    if args.output:
        from workspace_hygiene import external_output
        args.output = external_output(args.output)
    pe = PE(args.image)
    strings = pe.strings(args.strings)
    exports = pe.exports()
    result = dict(path=str(args.image), sha256=hashlib.sha256(pe.data).hexdigest(),
                  machine=hex(pe.machine), image_base=hex(pe.base), sections=pe.sections,
                  exported_symbol_count=len(exports), exports=exports,
                  imports=pe.imports(), strings=strings,
                  vtables=pe.vtables(args.vtables),
                  references=pe.rip_references({s['rva'] for s in strings}))
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'exported_symbol_count': len(exports), 'strings': len(strings),
                          'vtables': len(result['vtables']), 'references': len(result['references']),
                          'report': str(args.output)}, ensure_ascii=False))
        return
    print(json.dumps(dict(exported_symbol_count=len(exports), strings=strings,
                          vtables=result['vtables'], references=result['references']),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
