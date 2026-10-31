"""Exercise real expanded menu rows without mouse, keyboard or popup activation.

The disposable host builds native rows with its base input delegate suppressed.
Native strip layout and row-look drawing then run with a renderer borrowed during
that host's own frame. No simulated caption, fabricated width or OS input is
used as evidence. The long translation is private to this fixture.
"""
import ctypes as C
import json
import os
from pathlib import Path
import re
import struct
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from inspect_host import PE

build = out.parent
quality_case = json.loads(os.environ.get('TDCH_TEST_POPUP_CASE', '{}'))
source = quality_case.get('source', 'Cellular 2D')
target = quality_case.get('target', '二维细胞噪声的距离与边界模式')
private_dictionary = out / 'long-popup.json'
private_key = '@tdch-factory-text-v1:' + source
document = json.loads((build / 'translations/dictionary_zh.json').read_text('utf-8'))
if not quality_case:
    assert private_key in document['translations']
    document['translations'][private_key] = target
private_dictionary.write_text(json.dumps(document, ensure_ascii=False), 'utf-8')
k = C.WinDLL('kernel32')
k.GetModuleHandleW.argtypes = [C.c_wchar_p]
k.GetModuleHandleW.restype = C.c_void_p
k.ReadProcessMemory.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
k.VirtualProtect.argtypes = [C.c_void_p, C.c_size_t, C.c_ulong, C.POINTER(C.c_ulong)]
k.FlushInstructionCache.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t]
base = k.GetModuleHandleW('libTD.dll')
pe = PE(Path(app.installFolder) / 'bin/libTD.dll')
profile = (build / 'compatibility/native-ui-v1.sig').read_text('ascii').splitlines()


def memory(address, size):
    value = C.create_string_buffer(size)
    received = C.c_size_t()
    if address and k.ReadProcessMemory(C.c_void_p(-1), address, value, size, C.byref(received)) and received.value == size:
        return value.raw
    return b''


def qword(address):
    raw = memory(address, 8)
    return struct.unpack('<Q', raw)[0] if raw else 0


def signature(index):
    pattern = b''.join(b'.' if token == '??' else re.escape(bytes([int(token, 16)]))
                       for token in profile[index].split())
    matches = list(re.finditer(pattern, pe.data, re.DOTALL))
    assert len(matches) == 1, (index, len(matches))
    return base + pe.rva(matches[0].start())


def direct(address):
    assert memory(address, 1) == b'\xe8'
    return address + 5 + struct.unpack('<i', memory(address + 1, 4))[0]


tables = pe.vtables(r'^\.\?AV(PSI2_CallbackMenu|SI_MultiColumnStrip|UI_Button|si_parmtextchoicelook|PSI2_DialogPRM|PSI2_Vector)@@$', 151)


def table(name):
    matches = [row for row in tables if row['name'] == '.?AV' + name + '@@' and not row['this_offset']]
    assert len(matches) == 1, name
    return base + matches[0]['rva']


owner_table = table('PSI2_CallbackMenu')
strip_table = table('SI_MultiColumnStrip')
button_table = table('UI_Button')
look_table = table('si_parmtextchoicelook')
dialog_table = table('PSI2_DialogPRM')
vector_table = table('PSI2_Vector')
getter = signature(0)
Unary = C.CFUNCTYPE(None, C.c_void_p)
GetText = C.CFUNCTYPE(C.c_void_p, C.c_void_p, C.c_void_p)
construct = Unary(direct(getter + 0x25))
destroy = Unary(direct(getter + 0x83))
CopyKey = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_void_p)(qword(dialog_table + 20 * 8))
Draw = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_float, C.c_float)
draw_slot = owner_table + 118 * 8
original_draw_address = qword(draw_slot)
original_draw = Draw(original_draw_address)
strip_children_draw = Draw(qword(strip_table + 119 * 8))
DrawLook = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_float, C.c_float, C.c_float, C.c_float)
draw_row_look = DrawLook(qword(look_table + 8 * 8))
layout_strip = Unary(qword(strip_table + 30 * 8))
builder_address = qword(owner_table + 46 * 8)
# Resolve the final base delegate by its bounded call/epilogue structure.
# Absolute RVAs change when the host is rebuilt. Never call an unknown shape.
builder_function = pe.containing_function(builder_address - base)
assert builder_function and builder_function[0] == builder_address - base
builder_size = builder_function[1] - builder_function[0]
assert 64 < builder_size < 16384
tail_start = builder_size - 64
tail = memory(builder_address + tail_start, 64)
delegate_calls = list(re.finditer(
    rb'\x90\x49\x8b\xd5\x48\x8b\xce\xe8....\x4c\x8d\x9c\x24\xa8\x00\x00\x00',
    tail, re.DOTALL))
assert len(delegate_calls) == 1
delegate_call = builder_address + tail_start + delegate_calls[0].start() + 7
assert qword(look_table + 2 * 8) == signature(79)
assert qword(look_table + 10 * 8) == signature(80)
BuildRows = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p)(builder_address)
delegate = direct(delegate_call)
delegate_prefix = bytes.fromhex('48895c2408574883ec2080497008')
assert memory(delegate, len(delegate_prefix)) == delegate_prefix
delegate_bytes = memory(delegate, 10)
assert delegate_bytes == bytes.fromhex('48895c2408574883ec20')
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
for name in ('TDCH_WriteDisplayMetrics', 'TDCH_WriteHelpText', 'TDCH_WriteFontRecords'):
    getattr(native, name).argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(private_dictionary), str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
owners = set()
populated = {}
callback_errors = []
phases = {}
phase = 'warmup'
painted_frames = {}
last_painted_frame = -1
models = None
baseline = None
warmups = 0


def replace(address, data):
    protection = C.c_ulong()
    assert k.VirtualProtect(address, len(data), 0x40, C.byref(protection))
    try:
        C.memmove(address, data, len(data))
        assert k.FlushInstructionCache(C.c_void_p(-1), address, len(data))
    finally:
        assert k.VirtualProtect(address, len(data), protection.value, C.byref(protection))


def caption(look, raw=False):
    temporary = C.create_string_buffer(16)
    GetText(getter if raw else qword(look_table + 25 * 8))(look, C.addressof(temporary))
    try:
        data = qword(C.addressof(temporary))
        size = C.c_uint64.from_address(data + 0x30).value
        assert 0 < size < 16384
        return memory(qword(data + 0x18), size).rstrip(b'\0').decode('utf-8')
    finally:
        destroy(C.addressof(temporary))


def parameter_key(owner):
    vector = qword(owner + 0x320)
    if qword(vector) != vector_table:
        return ''
    dialog = qword(vector + 0xd0)
    if qword(dialog) != dialog_table:
        return ''
    temporary = C.create_string_buffer(16)
    construct(C.addressof(temporary))
    try:
        CopyKey(dialog, C.c_int32.from_address(vector + 0xd8).value, C.addressof(temporary))
        data = qword(C.addressof(temporary))
        size = C.c_uint64.from_address(data + 0x30).value
        assert 0 < size < 16384
        return memory(qword(data + 0x18), size).rstrip(b'\0').decode('utf-8')
    finally:
        destroy(C.addressof(temporary))


def menu_rows(owner):
    strip = qword(owner + 0x2e8)
    assert qword(strip) == strip_table
    count = C.c_uint32.from_address(strip + 0x1c).value
    assert 0 < count < 128
    array = qword(strip + 8)
    result = []
    for index in range(count):
        button = qword(array + 8 * index)
        assert qword(button) == button_table and qword(button + 0x20) == strip
        look = qword(button + 0x78)
        assert qword(look) == look_table and qword(look + 0xa8) == owner
        result.append({'button': button, 'look': look, 'source': caption(look, True)})
    return strip, result


def draw(owner, renderer, x, y):
    global last_painted_frame
    original_draw(owner, renderer, x, y)
    try:
        owners.add(owner)
        if populated and phase != 'warmup' and last_painted_frame != int(absTime.frame):
            # Native widget dimensions and child geometry come from strip
            # layout. Closed popup widgets are intentionally hidden; draw
            # their actual row looks with those native pixel bounds instead
            # of changing visibility or activating any window.
            for info in populated.values():
                strip = info['strip']
                layout_strip(strip)
                strip_children_draw(strip, renderer, x, y)
                for row in info['rows']:
                    button = row['button']
                    width = C.c_float.from_address(button + 0xa8).value
                    height = C.c_float.from_address(button + 0xac).value
                    draw_row_look(row['look'], renderer, x, y, width, height)
            painted_frames[phase] = painted_frames.get(phase, 0) + 1
            last_painted_frame = int(absTime.frame)
    except BaseException:
        callback_errors.append(traceback.format_exc())


callback = Draw(draw)
replace(draw_slot, struct.pack('<Q', C.cast(callback, C.c_void_p).value))
holder = op('/project1').create('baseCOMP', 'factory_popup')
holder.allowCooking = False
if quality_case:
    factory = holder.create(quality_case['type'])
    factory.currentPage = quality_case['page']
else:
    wrapper = holder.loadTox((Path(app.installFolder) / 'Samples/Palette/Generators/noise.tox').as_posix())
    factory = wrapper.op('noise')
    assert factory
    factory.currentPage = 'Noise'
factory_keys = {p.name for p in factory.pars() if p.isMenu and source in (p.menuLabels or [])
                and p.page and p.page.name == factory.currentPage.name}
assert factory_keys
row_counts = {len(factory.par[name].menuLabels) for name in factory_keys}
assert 2 not in row_counts
user_key = 'Usermenu'  # Public custom-parameter names must start with uppercase.
paint_scope = 'popup-paint-builtin' if quality_case else 'popup-paint-factory' 
factory.openParameters()
user = op('/project1').create('baseCOMP', 'user_same_menu')
page = user.appendCustomPage('User')
menu = page.appendMenu(user_key, label='User Menu')[0]
menu.menuNames = ['cell', 'star']
menu.menuLabels = [source, 'Stars 2D']
menu.val = 'cell'
user.currentPage = page
user.openParameters()
output = op('/project1').create('textTOP', 'unchanged_pixels')
output.par.text = source + '\nStars 2D'
preferences = {key: ui.preferences[key] for key in ui.preferences}


def snapshot():
    return [(node.path, [(p.name, p.label, str(p.mode), p.expr, str(p.val)) for p in node.pars()])
            for node in (factory, user)]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def later(function, frames=40):
    def guarded():
        try:
            assert not callback_errors, callback_errors
            function()
        except BaseException:
            (out / 'popup-menu-layout-error.txt').write_text(traceback.format_exc(), 'utf-8')
            k.TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def record(name):
    assert snapshot() == models
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (baseline == pixels()).all()
    data = {}
    for key, method in (('paint', 'TDCH_WriteHelpText'), ('metrics', 'TDCH_WriteDisplayMetrics'),
                        ('fonts', 'TDCH_WriteFontRecords')):
        path = out / (name + '-' + key + '.jsonl')
        assert getattr(native, method)(str(path))
        data[key] = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    data['menus'] = [{'sources': [r['source'] for r in info['rows']],
        'display': [caption(r['look']) for r in info['rows']],
        'nativeWidths': [C.c_float.from_address(r['button'] + 0x68).value for r in info['rows']],
        'flags': [memory(r['button'] + 0x70, 5).hex() for r in info['rows']]}
        for info in populated.values()]
    (out / (name + '-native-menu-state.json')).write_text(json.dumps({
        'menus': data['menus'], 'paintedFrames': painted_frames}, ensure_ascii=False, indent=2), 'utf-8')
    phases[name] = data
    return data


def warmup():
    global warmups, baseline, models, phase
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup)
        return
    models, baseline = snapshot(), pixels()
    # Suppress every base input-handling instruction before calling the
    # verified row-construction method in this disposable host only.
    replace(delegate, b'\xc3')
    try:
        event = C.create_string_buffer(0x100)
        C.c_ubyte.from_buffer(event, 0x68).value = 4
        for owner in list(owners):
            if parameter_key(owner) not in factory_keys | {user_key}:
                continue
            BuildRows(owner, C.addressof(event))
            strip, rows = menu_rows(owner)
            if source in {row['source'] for row in rows}:
                populated[owner] = {'strip': strip, 'rows': rows}
    finally:
        replace(delegate, delegate_bytes[:1])
    assert memory(delegate, 10) == delegate_bytes
    assert len(populated) == len(factory_keys) + 1, populated
    assert {len(info['rows']) for info in populated.values()} == row_counts | {2}
    assert native.TDCH_ClearDisplayRecords()
    phase = 'english'
    later(english)


def english():
    global phase
    data = record('english')
    assert all(menu['sources'] == menu['display'] for menu in data['menus'])
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    phase = 'chinese'
    # Rebuild through native construction/layout after a language change,
    # as reopening a menu does, without invoking its base input delegate.
    replace(delegate, b'\xc3')
    try:
        event = C.create_string_buffer(0x100)
        C.c_ubyte.from_buffer(event, 0x68).value = 4
        for owner in list(populated):
            BuildRows(owner, C.addressof(event))
            strip, rows = menu_rows(owner)
            populated[owner] = {'strip': strip, 'rows': rows}
    finally:
        replace(delegate, delegate_bytes[:1])
    later(chinese)


def chinese():
    global phase
    data = record('chinese')
    factory_menus = [row for row in data['menus'] if len(row['sources']) in row_counts]
    user_menu = next(row for row in data['menus'] if len(row['sources']) == 2)
    assert len(factory_menus) == len(factory_keys)
    assert all(row['display'][row['sources'].index(source)] == target for row in factory_menus), data['paint']
    assert user_menu['display'] == user_menu['sources']
    actual = [row for row in data['metrics'] if row['kind'] == 'popup' and not row['output']
              and row['original'] == source and row['display'] == target]
    assert actual, data['metrics']
    assert all(0 < row['required'] <= row['allocated'] + .05 for row in actual), actual
    assert any(row['scope'] == paint_scope and row['original'] == source
               and row['display'] == target for row in data['paint']), data['paint']
    assert any(row['scope'] == 'popup-paint-protected' and row['original'] == row['display'] == source
               for row in data['paint']), data['paint']
    assert any(row['role'] == 'glyph-draw' and row['chinese'] and not row['output']
               and row['displayFamily'] == 'Microsoft YaHei UI' for row in data['fonts'])
    # A look with a broken live owner must immediately lose factory scope.
    row = next(row for info in populated.values() if len(info['rows']) in row_counts
               for row in info['rows'] if row['source'] == source)
    owner = qword(row['look'] + 0xa8)
    C.c_void_p.from_address(row['look'] + 0xa8).value = None
    try:
        assert caption(row['look']) == source
    finally:
        C.c_void_p.from_address(row['look'] + 0xa8).value = owner
    assert caption(row['look']) == target
    native.TDCH_SetEnabled(0)
    assert native.TDCH_ClearDisplayRecords()
    phase = 'restored'
    later(restored)


def restored():
    data = record('restored')
    assert all(menu['sources'] == menu['display'] for menu in data['menus'])
    assert all(row['original'] == row['display'] for row in data['paint'] if row['scope'].startswith('popup-paint'))
    assert painted_frames.get('chinese', 0) > 0
    replace(draw_slot, struct.pack('<Q', original_draw_address))
    (out / 'popup-menu-layout-boundary.json').write_text(json.dumps({
        'qualifiedMenuRows': sorted(row_counts), 'qualifiedMenuCount': len(factory_keys),
        'qualityCase': quality_case, 'userRows': 2, 'fixtureTranslation': target,
        'actualNativeRowLookPaint': True, 'nativeLayoutGlyphsFit': True,
        'scope': 'Actual expanded-row drawing and native layout dimensions; popup window activation is excluded.',
        'translatedMetrics': [row for row in phases['chinese']['metrics']
            if row['kind'] == 'popup' and row['display'] == target],
        'sameCaptionUserRowsPreserved': True, 'brokenOwnerPreserved': True,
        'modelsPreferencesAndNonemptyOutputUnchanged': True, 'englishRestored': True,
        'noOSInputOrPopupActivation': True, 'paintedFrames': painted_frames,
    }, ensure_ascii=False, indent=2), 'utf-8')
    k.TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 90)
