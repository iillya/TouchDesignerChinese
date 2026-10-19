"""Verify production fast paths with diagnostic collection explicitly disabled."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from inspect_host import PE

build = out.parent
os.environ.pop('TDCH_TEST_ROOT')
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_CallCount.restype = C.c_uint64
native.TDCH_ReplacementCount.restype = C.c_uint64
assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'),
                             str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
assert native.TDCH_ClearDisplayRecords() == 0
assert native.TDCH_VerifyTemporary()
k = C.WinDLL('kernel32')
k.GetModuleHandleW.argtypes = [C.c_wchar_p]
k.GetModuleHandleW.restype = C.c_void_p
base = k.GetModuleHandleW('libTD.dll')
pe = PE(Path(app.installFolder) / 'bin/libTD.dll')
table = next(row for row in pe.vtables(r'^\.\?AVUI_Label@@$', max_methods=26) if row['this_offset'] == 0)
get_font = C.PYFUNCTYPE(C.c_void_p, C.c_void_p)(C.c_void_p.from_address(base + table['rva'] + 17 * 8).value)
look = C.create_string_buffer(0xa0)
native.TDCH_SetEnabled(0)
original_font = get_font(look)
before = C.string_at(original_font + 0x18, 0xc0)
native.TDCH_SetEnabled(1)
chinese_font = get_font(look)
assert chinese_font != original_font
backing = C.c_void_p.from_address(chinese_font + 0x58).value
assert C.string_at(C.c_void_p.from_address(backing + 0x18).value) == b'Microsoft YaHei UI'
assert C.string_at(original_font + 0x18, 0xc0) == before
native.TDCH_SetEnabled(0)
assert get_font(look) == original_font

holder = op('/project1').create('baseCOMP', 'production_factory_fixture')
holder.allowCooking = False
wrapper = holder.loadTox((Path(app.installFolder) / 'Samples/Palette/UI/Basic Widgets/Core/masterStringMenu.tox').as_posix())
factory = wrapper.op('masterStringMenu')
factory.currentPage = 'Field'
factory.openParameters()
panel = op('/project1').create('parameterCOMP', 'production_factory_reference')
panel.par.op = factory.path
panel.par.w = 1000
panel.par.h = 1400
user = op('/project1').create('textCOMP', 'production_user_text')
user.par.text = 'File On Field 中文'
user.par.w = 400
user.par.h = 200
outputs = []
for node in (panel, user):
    output = op('/project1').create('opviewerTOP')
    output.par.opviewer = node.path
    outputs.append(output)
preferences = {key: ui.preferences[key] for key in ui.preferences}
models = baseline = None
warmups = 0


def snapshot():
    return {node.path: [(p.name, p.label, p.expr, str(p.mode), str(p.val),
                         list(p.menuNames or []), list(p.menuLabels or [])) for p in node.pars()]
            for node in (factory, panel, user)}


def pixels():
    values = []
    for output in outputs:
        output.cook(force=True)
        value = output.numpyArray(delayed=False)
        assert value is not None and value.size and value[..., :3].max() > 0
        values.append(value.copy())
    return values


def later(function):
    def guarded():
        try:
            function()
        except BaseException:
            (out / 'production-error.txt').write_text(traceback.format_exc(), 'utf-8')
            k.TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=20)


def warmup():
    global warmups, models, baseline
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup)
        return
    models, baseline = snapshot(), pixels()
    native.TDCH_SetEnabled(1)
    later(chinese)


def unchanged():
    assert snapshot() == models
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert all((actual == expected).all() for actual, expected in zip(pixels(), baseline))
    assert native.TDCH_CallCount() == native.TDCH_ReplacementCount() == 0


def chinese():
    unchanged()
    native.TDCH_SetEnabled(0)
    later(restored)


def restored():
    unchanged()
    (out / 'production-boundary.json').write_text(json.dumps({
        'diagnosticsDisabled': True, 'chineseUIFontVerified': True, 'englishFontRestored': True,
        'originalFontParametersUnchanged': True, 'privateTranslationCopyVerified': True,
        'modelsAndPreferencesUnchanged': True, 'nonemptyUserOutputPixelsUnchanged': True,
        'productionDiagnosticCountersInactive': True,
        'dllSHA256': hashlib.sha256((build / 'TDChinese.dll').read_bytes()).hexdigest(),
    }, indent=2), 'utf-8')
    k.TerminateProcess(C.c_void_p(-1), 0)


later(warmup)
