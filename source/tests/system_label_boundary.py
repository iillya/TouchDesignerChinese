"""Verify native system labels, editable fields, cached output and lifetime."""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
native.TDCH_LabelSourceCount.restype = C.c_uint64
if native.TDCH_Initialize(str(repo / 'translations/dictionary_zh.json'),
                         str(repo / 'compatibility/native-ui-v1.sig')) != 11:
    raise RuntimeError(native.TDCH_Error())
native.TDCH_SetEnabled(0)
ui.openPreferences()
preferences = {key: ui.preferences[key] for key in ui.preferences}
fixture = None
models = {}
baseline = {}
result = {'pid': os.getpid(), 'sourceCounts': []}
words = {'Cancel': '\u53d6\u6d88', 'Save': '\u4fdd\u5b58',
         'Default Node Language': '\u9ed8\u8ba4\u8282\u70b9\u8bed\u8a00',
         'File': '\u6587\u4ef6'}


def guarded(fn):
    try:
        fn()
    except BaseException:
        (out / 'system-label-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


def later(fn, frames=30):
    run(lambda: guarded(fn), delayFrames=frames)


def records(name):
    path = out / (name + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def assert_paint(rows, source, display, scope='label-paint-system'):
    assert any(row['scope'] == scope and row['original'] == source
               and row['display'] == display and row['count'] for row in rows), (scope, source, display)


def images():
    result = {}
    for name in ('user_output', 'borrowed_label_output'):
        node = op('/project1/' + name)
        node.cook(force=True)
        pixels = node.numpyArray(delayed=False)
        assert pixels is not None and pixels.size, name
        result[name] = pixels.copy()
    return result


def remember_models():
    return {node.path: str(node.par.text.eval())
            for root in (op('/ui/dialogs/dialog_preferences'), fixture)
            for node in root.findChildren() if node.OPType == 'textCOMP'}


def begin():
    global fixture
    result['baseCount'] = native.TDCH_LabelSourceCount()
    fixture = op('/ui/dialogs').create('containerCOMP', 'tdch_label_fixture')
    original = op('/ui/dialogs/dialog_preferences/cancel/button/textbg')
    for name, mode, value in (('locked_label', 'locked', 'File'),
                              ('editable_label', 'editable', 'File'),
                              ('select_label', 'selectonly', 'Save')):
        node = fixture.copy(original, name=name)
        node.par.text = value
        node.par.editmode = mode
        node.par.w = 200
        node.par.h = 40
        node.openViewer()
    user = op('/project1').copy(original, name='user_label')
    user.par.text = 'File'
    user.par.w = 200
    user.par.h = 40
    user.openViewer()
    for name, target in (('user_output', user.path),
                         ('borrowed_label_output', fixture.op('locked_label').path)):
        output = op('/project1').create('opviewerTOP', name)
        output.par.opviewer = target
    later(warmup)


warmups = 0


def warmup():
    global warmups, baseline, models
    images()
    warmups += 1
    if warmups < 4:
        later(warmup, 15)
        return
    baseline = images()
    models = remember_models()
    rows = records('english')
    for word in ('Cancel', 'Save', 'Default Node Language', 'File'):
        assert_paint(rows, word, word)
    native.TDCH_SetEnabled(1)
    later(chinese)


redraw_attempts = 0


def chinese():
    global redraw_attempts
    rows = records('chinese')
    # Several SDK viewers start at the same position. The last user viewer can
    # occlude the locked system label, leaving only its older English paint.
    # Recreate only our own viewer before judging an unobserved Chinese paint.
    if not any(row['scope'] == 'label-paint-system' and row['original'] == 'File'
               and row['display'] == words['File'] for row in rows) and redraw_attempts < 3:
        redraw_attempts += 1
        fixture.op('locked_label').closeViewer()
        fixture.op('locked_label').openViewer()
        later(chinese)
        return
    for word, translated in words.items():
        assert_paint(rows, word, translated)
    assert_paint(rows, 'File', 'File', 'label-paint-user')
    assert_paint(rows, 'Save', 'Save', 'label-paint-user')
    for name, pixels in images().items():
        assert (pixels == baseline[name]).all(), name
    assert remember_models() == models, 'Text parameter values changed'
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    result['sourceCounts'].append(native.TDCH_LabelSourceCount())
    fixture.op('locked_label').par.editmode = 'editable'
    later(editable)


def editable():
    node = fixture.op('locked_label')
    node.par.text = 'Cancel'
    later(entered)


def entered():
    node = fixture.op('locked_label')
    assert str(node.par.text.eval()) == 'Cancel'
    rows = records('editable-change')
    assert_paint(rows, 'Cancel', 'Cancel', 'label-paint-user')
    node.par.editmode = 'locked'
    later(relocked)


def relocked():
    rows = records('relocked')
    assert_paint(rows, 'Cancel', words['Cancel'])
    assert str(fixture.op('locked_label').par.text.eval()) == 'Cancel'
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    rows = records('english-again')
    for word in ('Cancel', 'Save', 'Default Node Language'):
        assert_paint(rows, word, word)
    native.TDCH_SetEnabled(1)
    fixture.op('locked_label').par.type = 'multiline'
    later(multiline)


def multiline():
    result['sourceCounts'].append(native.TDCH_LabelSourceCount())
    fixture.op('locked_label').par.type = 'string'
    later(string_again)


def string_again():
    rows = records('string-again')
    assert_paint(rows, 'Cancel', words['Cancel'])
    result['sourceCounts'].append(native.TDCH_LabelSourceCount())
    fixture.destroy()
    later(finish)


def finish():
    result['finalCount'] = native.TDCH_LabelSourceCount()
    assert result['finalCount'] == result['baseCount'], result
    assert result['sourceCounts'][0] > result['baseCount'], result
    assert result['sourceCounts'][1] == result['baseCount'], result
    assert result['sourceCounts'][2] == result['sourceCounts'][0], result
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    result.update(passed=True, preferencesUnchanged=True, outputPixelsUnchanged=True)
    (out / 'system-label-result.json').write_text(json.dumps(result, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(begin, 90)
