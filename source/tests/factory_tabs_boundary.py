"""Verify qualified factory tabs, same-word user tabs and actual tab layout.

Run only in a fresh SDK-created project on run_host.py's private desktop.
Factory Field uses its qualified translation; user Field stays raw even when
the dictionary also contains a global translation for Field.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
build = out.parent
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
native.TDCH_WriteDisplayMetrics.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'),
                             str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
holder = op('/project1').create('baseCOMP', 'factory_tabs_fixture')
holder.allowCooking = False
asset = 'UI/Basic Widgets/Core/masterStringMenu.tox'
wrapper = holder.loadTox((Path(app.installFolder) / 'Samples/Palette' / asset).as_posix())
factory = wrapper.op('masterStringMenu')
assert factory and 'Field' in [p.name for p in factory.customPages]
factory.currentPage = 'Field'
factory.openParameters()
user = op('/project1').create('baseCOMP', 'same_word_user_tabs')
page = user.appendCustomPage('Field')
page.appendStr('Userfield', label='Field')[0].val = 'Field'
user.appendCustomPage('Display').appendStr('Userdisplay', label='Display')[0].val = 'Display'
user.currentPage = page
user.openParameters()
panel = op('/project1').create('parameterCOMP', 'factory_parameter_reference')
panel.par.op = factory.path
panel.par.w = 1000
panel.par.h = 1400
output = op('/project1').create('opviewerTOP', 'factory_parameter_output')
output.par.opviewer = panel.path
preferences = {key: ui.preferences[key] for key in ui.preferences}
models = baseline = None
warmups = 0
attempts = 0
phases = {}


def later(callback, frames=20):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'factory-tabs-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    return {node.path: {'pages': [p.name for p in node.customPages],
        'parameters': [(p.name, p.label, p.expr, str(p.mode), str(p.val),
                        list(p.menuNames or []), list(p.menuLabels or [])) for p in node.pars()]}
        for node in (factory, user)}


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def unchanged():
    assert snapshot() == models, 'Factory or user model changed'
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels() == baseline).all(), 'Referenced user output changed'


def records(phase):
    path = out / (phase + '-help.jsonl')
    assert native.TDCH_WriteHelpText(str(path))
    text = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    path = out / (phase + '-metrics.jsonl')
    assert native.TDCH_WriteDisplayMetrics(str(path))
    metrics = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    phases[phase] = {'text': text, 'metrics': metrics}
    return text, metrics


def warmup():
    global warmups, models, baseline
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup, 15)
        return
    models, baseline = snapshot(), pixels()
    records('english')
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    global attempts
    unchanged()
    text, metrics = records('chinese')
    target = [r for r in metrics if r['kind'] == 'tab' and r['original'] == 'Field' and
              r['display'] == '字段' and r['chinese'] and not r['output']]
    painted = any(r['scope'] == 'factory-ui-getter' and r['original'] == 'Field' and
                  r['display'] == '字段' for r in text)
    if (not target or not painted) and attempts < 3:
        attempts += 1
        factory.openParameters()
        native.TDCH_SetEnabled(0)
        native.TDCH_SetEnabled(1)
        later(chinese)
        return
    assert target and painted, {'fieldTabs': target, 'painted': painted, 'records': text}
    assert any(r['kind'] == 'tab' and r['original'] == r['display'] == 'Field' and
               r['chinese'] and not r['output'] for r in metrics), metrics
    assert any(r['kind'] == 'tab' and r['original'] == r['display'] == 'Display' and
               r['chinese'] and not r['output'] for r in metrics), 'User Display page must remain raw'
    assert any(r['scope'] == 'tab-measure' and r['original'] == 'Field' and r['display'] == '字段'
               for r in text), text
    owners = {r['owner'] for r in target}
    for owner in owners:
        # Native empty entries are hidden separators/trailing spacing. Their
        # zero allocation has no caption to paint; check the visible tabs.
        group = sorted((r for r in metrics if r['owner'] == owner and r['kind'] == 'tab' and r['original']),
                       key=lambda r: r['start'])
        for row in group:
            assert row['allocated'] + 0.05 >= row['required'], row
        for a, b in zip(group, group[1:]):
            assert a['start'] + a['allocated'] <= b['start'] + 0.05, (a, b)
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(0)
    later(restored)


def restored():
    global attempts
    unchanged()
    text, metrics = records('restored')
    assert all(r['original'] == r['display'] for r in text if r['scope'] == 'factory-ui-getter')
    fields = [r for r in metrics if r['kind'] == 'tab' and r['original'] == 'Field' and not r['output']]
    if (not fields or any(r['chinese'] or r['display'] != 'Field' for r in fields)) and attempts < 6:
        attempts += 1
        factory.openParameters()
        later(restored)
        return
    assert fields and all(not r['chinese'] and r['display'] == 'Field' for r in fields), fields
    (out / 'factory-tabs-boundary.json').write_text(json.dumps({
        'asset': asset, 'factoryFieldTabs': [r for r in phases['chinese']['metrics']
            if r['kind'] == 'tab' and r['original'] == 'Field'],
        'factoryTabMeasuredAndPainted': True, 'sameWordUserTabPreserved': True,
        'factoryTabsFitAndDoNotOverlap': True, 'englishRestored': True,
        'modelsAndPreferencesUnchanged': True, 'nonemptyUserOutputPixelsUnchanged': True,
        'inputHashes': {p.relative_to(build).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (build / 'TDChinese.dll', build / 'translations/dictionary_zh.json',
                      build / 'compatibility/native-ui-v1.sig', build / 'compatibility/palette-ui-v1.templates')},
    }, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 45)
