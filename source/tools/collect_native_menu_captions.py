"""Inventory native menu-definition tables without launching or changing the host.

The schema is discovered from string/callback/command pointers, not stored RVAs.
Results are candidates for review, not evidence that every menu has been painted.
Only output outside the source repository is allowed.
"""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import json
from pathlib import Path
import struct

from inspect_host import PE
from audit_dictionary import dictionary, ROOT


def collect(image: PE):
    readable = [s for s in image.sections if s['name'] in ('.rdata', '.data')]
    executable = next(s for s in image.sections if s['name'] == '.text')

    def string(pointer):
        rva = pointer - image.base
        if not any(s['rva'] <= rva < s['rva'] + s['size'] for s in readable):
            return None
        try:
            value = image.string(rva)
        except (ValueError, IndexError):
            return None
        return value if len(value) <= 512 and all(32 <= ord(c) < 127 for c in value) else None

    def row(offset):
        caption, callback, command, flags = struct.unpack_from('<QQQQ', image.data, offset)
        label = string(caption)
        if label is None or flags != 0:
            return None
        callback_rva = callback - image.base
        code = executable['rva'] <= callback_rva < executable['rva'] + executable['size']
        if callback and not code:
            return None
        action = string(command) if command else ''
        if action is None:
            return None
        if not label and (callback or command):
            return None
        if label and not callback:
            return None
        return {'caption': label, 'callbackRva': callback_rva if callback else None,
                'command': action, 'definitionRva': image.rva(offset)}

    groups = []
    consumed = set()
    for section in readable:
        end = section['raw'] + section['size']
        for offset in range(section['raw'], end - 31, 8):
            if offset in consumed:
                continue
            rows = []
            current = offset
            while current + 32 <= end and len(rows) < 512:
                entry = row(current)
                if entry is None:
                    break
                rows.append(entry)
                current += 32
            # Empty padding alone is not a definition. Require a consecutive
            # run of at least three executable menu callbacks and captions.
            if sum(bool(entry['caption'] and entry['callbackRva']) for entry in rows) < 3:
                continue
            while rows and not rows[-1]['caption']:
                rows.pop()
            if not rows:
                continue
            groups.append(rows)
            consumed.update(offset + 32 * index for index in range(len(rows)))
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path, default=ROOT / 'translations/dictionary_zh.json')
    args = parser.parse_args()
    target = args.output.resolve()
    if target == ROOT or ROOT in target.parents:
        parser.error('Write inventory under TEMP or another external directory.')
    image = PE(args.image)
    groups = collect(image)
    translations = dictionary(args.dictionary)
    captions = sorted({entry['caption'] for group in groups for entry in group if entry['caption']})
    data = {'image': str(args.image), 'sha256': hashlib.sha256(image.data).hexdigest(),
            'schema': 'ASCII caption, executable callback, optional ASCII command, zero flags; stride 32',
            'scope': 'Native menu-definition candidates; not complete runtime or painted coverage.',
            'groups': groups, 'captionCount': len(captions),
            'covered': {word: translations[word] for word in captions if word in translations},
            'missing': [word for word in captions if word not in translations]}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({'groups': len(groups), 'captions': len(captions), 'missing': len(data['missing'])}))


if __name__ == '__main__':
    main()
