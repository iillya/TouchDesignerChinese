"""Verify main UI labels and built-in toggle literals without changing data."""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
build = out.parent
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'),
                             str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
dictionary = json.loads((build / 'translations/dictionary_zh.json').read_text('utf-8'))['translations']
labels = ('Pane Layout', 'New Layout', 'Palette', 'Realtime', 'Range Limit', 'WIKI', 'FORUM', 'TUTORIALS')
preferences = {key: ui.preferences[key] for key in ui.preferences}
models = []
for name, value in (('on_fixture', 1), ('off_fixture', 0)):
    node = op('/project1').create('constantCHOP', name)
    node.par.single = value
    node.currentPage = 'Channel'
    node.openParameters()
    models.append(node)
user_panel = op('/project1').create('parameterCOMP', 'user_parameter_panel')
user_panel.par.op = models[0].path
user_panel.par.w = 600
user_panel.par.h = 600
user_panel.openViewer()
output = op('/project1').create('opviewerTOP', 'user_parameter_output')
output.par.opviewer = user_panel.path
native.TDCH_SetEnabled(0)
baseline = None
values = None
result = {}


def guarded(fn):
    try:
        fn()
    except BaseException:
        (out / 'main-ui-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


def later(fn, frames=30):
    run(lambda: guarded(fn), delayFrames=frames)


def snapshot():
    return [[(p.name, p.label, str(p.eval())) for p in node.pars()] for node in models]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def records(name):
    path = out / (name + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(s) for s in path.read_text('utf-8').splitlines()]


def check(rows, scope, source, display):
    assert any(r['scope'] == scope and r['original'] == source and r['display'] == display and r['count']
               for r in rows), (scope, source, display)


warmups = 0


def warmup():
    global warmups, baseline, values
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup, 15)
        return
    baseline = pixels()
    values = snapshot()
    rows = records('english')
    for word in labels:
        check(rows, 'label-paint-system', word, word)
    for word in ('On', 'Off'):
        check(rows, 'toggle-system', word, word)
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    rows = records('chinese')
    for word in labels:
        check(rows, 'label-paint-system', word, dictionary[word])
    for word in ('On', 'Off'):
        check(rows, 'toggle-system', word, dictionary[word])
    assert snapshot() == values
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels() == baseline).all(), 'User parameter output changed'
    assert not any(r['scope'] == 'toggle-output' and r['original'] != r['display'] for r in rows)
    result['mainLabelsPaintedChinese'] = len(labels)
    result['toggleLiteralsPassedUtf8Renderer'] = ['On', 'Off']
    result['parameterValuesUnchanged'] = True
    result['preferencesUnchanged'] = True
    result['userPixelsUnchanged'] = True
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    rows = records('english-again')
    previous = [json.loads(s) for s in (out / 'chinese.jsonl').read_text('utf-8').splitlines()]
    # Compare fresh counts to the saved Chinese phase, not old observations.
    old = {(r['scope'], r['original'], r['display']): r['count'] for r in previous}
    for word in labels + ('On', 'Off'):
        scope = 'toggle-system' if word in ('On', 'Off') else 'label-paint-system'
        check(rows, scope, word, word)
        assert next(r['count'] for r in rows if (r['scope'], r['original'], r['display']) ==
                    (scope, word, word)) > old.get((scope, word, word), 0)
    assert snapshot() == values
    assert (pixels() == baseline).all()
    result['englishAfterSwitch'] = True
    (out / 'main-ui-boundary.json').write_text(json.dumps(result, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 90)
