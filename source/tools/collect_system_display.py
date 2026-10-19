"""Collect actual system-label paint by widget path in an isolated SDK host.

Open one documented host dialog without OS input. Language phases preserve
source text parameters, preferences and nonempty user pixels. This records only
painted native label paths: metadata and unvisited states remain separate.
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
method = os.environ.get('TDCH_TEST_SYSTEM_METHOD', 'openPreferences')
methods = frozenset(('openBeat', 'openBookmarks', 'openCOMPEditor', 'openConsole',
    'openErrors', 'openExportMovie', 'openImportFile', 'openMIDIDeviceMapper',
    'openNewProject', 'openOperatorSnippets', 'openPerformanceMonitor',
    'openPreferences', 'openSearch', 'openTextport', 'openVersion', 'openWindowPlacement'))
assert method in methods
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteSystemLabelPaint.argtypes = [C.c_wchar_p]
native.TDCH_WriteFontRecords.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'),
    str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
reference = op('/project1').create('textCOMP', 'user_caption_reference')
reference.par.text = 'File Save Cancel / 中文用户文字'
reference.par.w, reference.par.h = 800, 80
output = op('/project1').create('opviewerTOP', 'unchanged_user_pixels')
output.par.opviewer = reference.path
if method == 'openCOMPEditor':
    subject = op('/project1').create('baseCOMP', 'owned_component_editor')
    ui.openCOMPEditor(subject.path)
else:
    getattr(ui, method)()
preferences = {key: ui.preferences[key] for key in ui.preferences}
phases = {}
models = None
baseline = None
warmups = 0


def write(name, value):
    (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf-8')


def later(function, frames=45):
    def guarded():
        try:
            function()
        except BaseException:
            write('system-display-error.json', {'method': method, 'error': traceback.format_exc()})
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    result = {}
    for node in op('/ui/dialogs').findChildren():
        if node.OPType not in ('textCOMP', 'buttonCOMP'):
            continue
        parameter = getattr(node.par, 'text' if node.OPType == 'textCOMP' else 'label', None)
        if parameter is None:
            continue
        mode = str(parameter.mode)
        result[node.path] = {'mode': mode, 'expression': parameter.expr,
            'constant': str(parameter.val) if mode == 'ParMode.CONSTANT' else None}
    return result


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def unchanged():
    actual = snapshot()
    if actual != models:
        write('changed-source-models.json', {'before': models, 'after': actual})
    assert actual == models, 'System text source models changed'
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert reference.par.text.val == 'File Save Cancel / 中文用户文字'
    assert (pixels() == baseline).all(), 'Nonempty user output changed'


def record(name):
    path = out / (name + '-paint.jsonl')
    assert native.TDCH_WriteSystemLabelPaint(str(path))
    paint = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    font_path = out / (name + '-fonts.jsonl')
    assert native.TDCH_WriteFontRecords(str(font_path))
    phases[name] = {'paint': paint, 'fonts': [json.loads(line)
        for line in font_path.read_text('utf-8').splitlines()]}
    return paint


def warmup():
    global warmups, models, baseline
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup, 20)
        return
    models, baseline = snapshot(), pixels()
    assert native.TDCH_ClearDisplayRecords()
    later(english)


def english():
    unchanged()
    rows = record('english')
    # Each new source/target record starts in a clean phase; earlier English
    # counts cannot be mistaken for failed Chinese drawing.
    assert all(row['original'] == row['display'] for row in rows if not row['output'])
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    unchanged()
    record('chinese')
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(0)
    later(restored)


def restored():
    unchanged()
    rows = record('restored')
    assert all(row['original'] == row['display'] for row in rows if not row['output'])
    seen = {row['path'] for row in phases['chinese']['paint'] if not row['output'] and row['count'] > 0}
    resources = ('TDChinese.dll', 'translations/dictionary_zh.json', 'compatibility/native-ui-v1.sig',
                 'compatibility/palette-ui-v1.templates')
    write('system-display-catalog.json', {'finished': True, 'method': method,
        'paintedLabelPaths': len(seen), 'phases': phases, 'sourceModels': models,
        'sourceModelsAndPreferencesUnchanged': True, 'nonemptyUserOutputUnchanged': True,
        'englishRestoredForObservedLabels': True, 'noOSInput': True,
        'inputHashes': {name: hashlib.sha256((build / name).read_bytes()).hexdigest() for name in resources},
        'collectorSHA256': hashlib.sha256(Path(os.environ['TDCH_TEST_SCRIPT']).read_bytes()).hexdigest(),
        'scope': 'Actual native system-label drawing by widget path. Other native text engines, '
                 'unpainted labels, inactive pages and menus remain unverified.'})
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 90)
