"""Check closed native menu labels, selected keys and user panel pixels."""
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
assert native.TDCH_Initialize(str(repo / 'translations/dictionary_zh.json'),
                             str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
dictionary = json.loads((repo / 'translations/dictionary_zh.json').read_text('utf-8'))['translations']
node = op('/project1').create('constantCHOP', 'native_choice_fixture')
node.currentPage = 'Common'
node.openParameters()
panel = op('/project1').create('parameterCOMP', 'user_menu_panel')
panel.par.op = node.path
panel.par.w = 600
panel.par.h = 600
panel.openViewer()
output = op('/project1').create('opviewerTOP', 'user_menu_output')
output.par.opviewer = panel.path
custom = op('/project1').create('baseCOMP', 'custom_menu_fixture')
custom_page = custom.appendCustomPage('User Page')
custom_menu = custom_page.appendMenu('Usermenu', label='User Menu')[0]
custom_menu.menuNames = ['file', 'hold']
custom_menu.menuLabels = ['File', 'Hold']
custom_menu.val = 'hold'
custom.currentPage = custom_page
custom.openParameters()
preferences = {key: ui.preferences[key] for key in ui.preferences}
native.TDCH_SetEnabled(0)
baseline = None
models = None
warmups = 0
result = {}
words = ('Resample At Maximum Rate', 'DAT Table by Index')


def guarded(fn):
    try:
        fn()
    except BaseException:
        (out / 'native-choice-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


def later(fn, frames=30):
    run(lambda: guarded(fn), delayFrames=frames)


def snapshot():
    return [(p.name, p.label, str(p.eval()), list(p.menuNames or []), list(p.menuLabels or []))
            for target in (node, custom) for p in target.pars()]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def records(name):
    path = out / (name + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(s) for s in path.read_text('utf-8').splitlines()]


def check(rows, source, display):
    assert any(r['scope'] == 'choice-paint-system' and r['original'] == source and r['display'] == display
               and r['count'] for r in rows), (source, display)


def warmup():
    global warmups, baseline, models
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup, 15)
        return
    baseline = pixels()
    models = snapshot()
    rows = records('english')
    for word in words:
        check(rows, word, word)
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    rows = records('chinese')
    for word in words:
        check(rows, word, dictionary[word])
    assert snapshot() == models, 'Parameter value or menu metadata changed'
    assert any(r['scope'] == 'choice-paint-custom' and r['original'] == 'Hold' and r['display'] == 'Hold' for r in rows), 'Custom menu label was not preserved'
    assert not any(r['scope'] == 'choice-paint-custom' and r['original'] != r['display'] for r in rows)
    assert (pixels() == baseline).all(), 'User menu panel pixels changed'
    assert not any(r['scope'] == 'choice-paint-output' and r['original'] != r['display'] for r in rows)
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    rows = records('english-again')
    previous = [json.loads(s) for s in (out / 'chinese.jsonl').read_text('utf-8').splitlines()]
    old = {(r['scope'], r['original'], r['display']): r['count'] for r in previous}
    for word in words:
        check(rows, word, word)
        assert next(r['count'] for r in rows if (r['scope'], r['original'], r['display']) ==
                    ('choice-paint-system', word, word)) > old[('choice-paint-system', word, word)]
    assert snapshot() == models
    assert (pixels() == baseline).all()
    node.par.exportmethod = 'datname'
    native.TDCH_SetEnabled(1)
    later(changed_choice)


def changed_choice():
    assert node.par.exportmethod.eval() == 'datname'
    check(records('selected-name'), 'DAT Table by Name', dictionary['DAT Table by Name'])
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    result.update(nativeMenuLabelsChinese=list(words) + ['DAT Table by Name'], englishAfterSwitch=True,
                  parameterValuesAndMenuMetadataUnchanged=True, userPixelsUnchanged=True,
                  intentionalMenuSelectionKey='datname', customMenuLabelsUnchanged=True, preferencesUnchanged=True)
    (out / 'native-choice-boundary.json').write_text(json.dumps(result, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 90)
