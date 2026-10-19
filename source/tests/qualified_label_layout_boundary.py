"""Exercise long qualified labels through native layout and actual text drawing.

The deliberate long translation belongs only to this fixture's dictionary.
Original factory metadata, a same-caption user parameter and nonempty output
remain unchanged while the native label measures and paints both languages.
"""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
build = out.parent
source = 'Source Type'
target = '媒体来源类型与文件选择方式'
dictionary = out / 'long-label.json'
document = json.loads((build / 'translations/dictionary_zh.json').read_text('utf-8'))
document['translations']['@tdch-factory-text-v1:' + source] = target
dictionary.write_text(json.dumps(document, ensure_ascii=False), 'utf-8')
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
for name in ('TDCH_WriteDisplayMetrics', 'TDCH_WriteHelpText', 'TDCH_WriteFontRecords'):
    getattr(native, name).argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(dictionary), str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
holder = op('/project1').create('baseCOMP', 'factory_long_label')
holder.allowCooking = False
wrapper = holder.loadTox((Path(app.installFolder) / 'Samples/Palette/Tools/moviePlayer.tox').as_posix())
factory = wrapper.op('moviePlayer')
factory.currentPage = factory.customPages[0]
factory.openParameters()
user = op('/project1').create('baseCOMP', 'user_same_label')
page = user.appendCustomPage('Control')
page.appendToggle('Sourcetype', label=source)
user.currentPage = page
user.openParameters()
panel = op('/project1').create('parameterCOMP', 'unchanged_parameter_reference')
panel.par.op = factory.path
panel.par.w = 1100
panel.par.h = 1200
output = op('/project1').create('opviewerTOP', 'unchanged_user_output')
output.par.opviewer = panel.path
preferences = {key: ui.preferences[key] for key in ui.preferences}
phases = {}
warmups = 0
retries = 0
baseline = None
models = None


def later(callback, frames=25):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'qualified-label-layout-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    return [(node.path, [(p.name, p.label, str(p.mode), p.expr, str(p.val)) for p in node.pars()])
            for node in (factory, user)]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def records(phase):
    rows = {}
    for key, method in (('metrics', 'TDCH_WriteDisplayMetrics'), ('paint', 'TDCH_WriteHelpText'),
                        ('fonts', 'TDCH_WriteFontRecords')):
        path = out / (phase + '-' + key + '.jsonl')
        assert getattr(native, method)(str(path))
        rows[key] = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    phases[phase] = rows
    return rows


def unchanged():
    assert models == snapshot()
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (baseline == pixels()).all()


def warmup():
    global warmups, baseline, models
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup)
        return
    baseline, models = pixels(), snapshot()
    assert native.TDCH_ClearDisplayRecords()
    factory.openParameters()
    later(english)


def english():
    unchanged()
    records('english')
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    global retries
    unchanged()
    rows = records('chinese')
    actual = [row for row in rows['metrics'] if row['kind'] == 'parameter-label'
              and row['original'] == source and row['display'] == target and not row['output']]
    if not actual and retries < 3:
        retries += 1
        factory.openParameters()
        later(chinese)
        return
    assert actual, rows['metrics']
    assert any(row['scope'] == 'parameter-label-paint' and row['original'] == source
               and row['display'] == target for row in rows['paint']), rows['paint']
    assert all(row['required'] > 0 and row['allocated'] + .05 >= row['required'] for row in actual), actual
    assert all(row['display'] != target for row in rows['paint']
               if row['scope'] in ('choice-paint-custom', 'parameter-label-output'))
    assert any(row['scope'] == 'parameter-label-custom' and row['original'] == row['display'] == source
               for row in rows['paint']), 'Same-caption user label did not retain its original text'
    assert any(row['role'] == 'glyph-draw' and row['chinese'] and not row['output']
               and row['displayFamily'] == 'Microsoft YaHei UI' for row in rows['fonts'])
    native.TDCH_SetEnabled(0)
    assert native.TDCH_ClearDisplayRecords()
    later(restored)


def restored():
    unchanged()
    rows = records('restored')
    assert any(row['kind'] == 'parameter-label' and row['original'] == row['display'] == source
               and not row['output'] for row in rows['metrics']), rows['metrics']
    assert all(row['original'] == row['display'] for row in rows['paint']
               if row['scope'] == 'parameter-label-paint')
    result = {'source': source, 'fixtureTranslation': target,
              'translatedLabelMetrics': [row for row in phases['chinese']['metrics']
                  if row['kind'] == 'parameter-label' and row['display'] == target],
              'actualNativeTextPaintObserved': True, 'glyphsFit': True,
              'modelsAndPreferencesUnchanged': True, 'nonemptyOutputPixelsUnchanged': True,
              'englishRestored': True, 'redrawRetries': retries}
    (out / 'qualified-label-layout-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 45)
