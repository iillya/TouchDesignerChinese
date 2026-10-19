"""Native tooltip interfaces for owned host boundary tests.

Imports initialize only the calling disposable host. No OS input is generated.
"""
import ctypes as C
import os
from pathlib import Path
import re
import struct
import sys

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
sys.dont_write_bytecode = True
from inspect_host import PE
from audit_dictionary import dictionary as read_dictionary

k = C.WinDLL('kernel32')
k.GetModuleHandleW.argtypes = [C.c_wchar_p]
k.GetModuleHandleW.restype = C.c_void_p
k.ReadProcessMemory.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
k.VirtualProtect.argtypes = [C.c_void_p, C.c_size_t, C.c_ulong, C.POINTER(C.c_ulong)]
base = k.GetModuleHandleW('libTD.dll')
module = C.create_unicode_buffer(32768)
k.GetModuleFileNameW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_uint32]
assert k.GetModuleFileNameW(base, module, len(module))
pe = PE(Path(module.value))
profile = (repo / 'compatibility/native-ui-v1.sig').read_text('ascii').splitlines()


def memory(address, size):
    buffer = C.create_string_buffer(size)
    received = C.c_size_t()
    if address and k.ReadProcessMemory(C.c_void_p(-1), address, buffer, size, C.byref(received)) and received.value == size:
        return buffer.raw
    return b''


def qword(address):
    raw = memory(address, 8)
    return struct.unpack('<Q', raw)[0] if raw else 0


def text(address):
    data = qword(address)
    raw = memory(data, 0x38)
    if not raw:
        return ''
    chars = struct.unpack_from('<Q', raw, 0x18)[0]
    size = struct.unpack_from('<Q', raw, 0x30)[0]
    return memory(chars, size).rstrip(b'\0').decode('utf-8') if 0 < size < 16384 else ''


def signature(index):
    expression = b''.join(b'.' if value == '??' else re.escape(bytes([int(value, 16)]))
                          for value in profile[index].split())
    matches = list(re.finditer(expression, pe.data, re.DOTALL))
    assert len(matches) == 1, (index, len(matches))
    return base + pe.rva(matches[0].start())


def rip(instruction, size):
    return instruction + size + struct.unpack('<i', memory(instruction + 3, 4))[0]


def direct(instruction):
    assert memory(instruction, 1) == b'\xe8'
    return instruction + 5 + struct.unpack('<i', memory(instruction + 1, 4))[0]


tables = pe.vtables(r'^\.\?AV(SI_ParmLabel|PSI2_Vector|PSI2_CallbackMenu|si_ParmVecButton|PSI2_ParmOpMenu)@@$', max_methods=138)


def table(name):
    rows = [row for row in tables if row['name'] == '.?AV' + name + '@@' and row['this_offset'] == 0]
    assert len(rows) == 1, name
    return base + rows[0]['rva']


label_table = table('SI_ParmLabel')
vector_table = table('PSI2_Vector')
choice_table = table('PSI2_CallbackMenu')
button_table = table('si_ParmVecButton')
parameter_menu_table = table('PSI2_ParmOpMenu')
getter = signature(0)
Unary = C.PYFUNCTYPE(None, C.c_void_p)
ctor, dtor = Unary(direct(getter + 0x25)), Unary(direct(getter + 0x83))
Help = C.PYFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p)
Show = C.PYFUNCTYPE(None, C.c_void_p, C.c_int)(signature(39))
end = signature(42)
primary_global = rip(signature(40) + 0x13, 8)
secondary_global = rip(signature(41), 7)
owner_global = rip(end + 0xf, 7)
event_global = rip(signature(39) + 0x62, 7)
# The native hide helper clears the same current-owner global. Find that exact
# RIP-relative store, then verify its prologue before calling the helper.
close_candidates = []
for match in re.finditer(rb'\x48\xc7\x05....\x00\x00\x00\x00', pe.data, re.DOTALL):
    address = base + pe.rva(match.start())
    if rip(address, 11) == owner_global:
        function = pe.containing_function(address - base)
        if function and memory(base + function[0], 10) == bytes.fromhex('48 89 5c 24 08 57 48 83 ec 20'):
            close_candidates.append(base + function[0])
assert len(close_candidates) == 1
Close = C.PYFUNCTYPE(None, C.c_void_p, C.c_int)(close_candidates[0])
# A transient native value-popup suppresses extended help. Clear it only in
# this disposable test, restoring it before returning to the event loop.
vector_help = qword(vector_table + 20 * 8)
code = memory(vector_help, 1600)
branch = list(re.finditer(rb'\x41\xf6\x44\x24\x68\x03\x0f\x84....\x48\x83\x3d....\x00', code, re.DOTALL))
assert len(branch) == 1
override_global = rip(vector_help + branch[0].start() + 12, 8)

native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
dictionary_path = repo / 'translations/dictionary_zh.json'
translations = read_dictionary(dictionary_path)
if os.environ.get('TDCH_TEST_TOOLTIP_LONG_TARGET') == '1':
    for source in translations:
        if source.startswith(('The optional first CHOP input on Constant', 'This is used with the second input as described above')):
            translations[source] = '中文边界验证' * 120
    dictionary_path = out / 'long-target-dictionary.json'
    dictionary_path.write_text(json.dumps({'$schema': 'sp-translation-v1', 'language': 'zh-CN',
        'translations': translations}, ensure_ascii=False), 'utf-8')
assert native.TDCH_Initialize(str(dictionary_path), str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()


def classof(pointer):
    table_pointer = qword(pointer)
    if not base < table_pointer < base + pe.image_size:
        return ''
    locator = qword(table_pointer - 8)
    raw = memory(locator, 24)
    if len(raw) != 24:
        return ''
    sig, offset, cd, td, hierarchy, selfrva = struct.unpack('<6I', raw)
    if sig != 1 or base + selfrva != locator:
        return ''
    return memory(base + td + 16, 200).split(b'\0')[0].decode('ascii', errors='replace')


def replace_slot(slot, value):
    protection = C.c_ulong()
    assert k.VirtualProtect(slot, 8, 0x40, C.byref(protection))
    C.c_void_p.from_address(slot).value = value
    assert k.VirtualProtect(slot, 8, protection.value, C.byref(protection))


def snapshot(node):
    return [(p.name, p.label, p.help, str(p.eval()), str(p.expr), str(p.mode)) for p in node.pars()]


def popup_displays(owner, source, allow_detached=False):
    saved_flags = C.c_ubyte.from_address(owner + 0x71).value
    saved_owner = qword(owner_global)
    C.c_ubyte.from_address(owner + 0x71).value = saved_flags & ~8
    try:
        Show(owner, 1)
        attached = qword(owner_global) == owner
        assert attached or allow_detached
        if not attached:
            # Some inactive editor fields have no popup parent on a private
            # desktop. Model only the displayed-owner marker; native Show has
            # already populated the real labels/context. Report this explicitly.
            C.c_void_p.from_address(owner_global).value = owner
        look = qword(primary_global)
        stored = text(look + 0x68)
        assert stored == source
        get = C.PYFUNCTYPE(C.c_void_p, C.c_void_p, C.c_void_p)(qword(qword(look) + 25 * 8))
        displays = []
        for mode in (1, 0, 1):
            native.TDCH_SetEnabled(mode)
            temporary = C.create_string_buffer(16)
            get(look, temporary)
            displays.append(text(C.addressof(temporary)))
            dtor(temporary)
            assert text(look + 0x68) == stored
        return {'source': source, 'display': displays, 'nativePopupAttached': attached,
                'isolatedOwnerCookie': not attached, 'nativeCacheUnchanged': True}
    finally:
        Close(owner, 0)
        C.c_void_p.from_address(owner_global).value = saved_owner
        C.c_ubyte.from_address(owner + 0x71).value = saved_flags
