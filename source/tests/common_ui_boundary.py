"""Check common pane choices after initialization in Chinese, including output boundaries."""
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
preferences = {key: ui.preferences[key] for key in ui.preferences}
fixtures = []
for name, page, parameter, label in (
        ('look', 'Look', 'topfill', 'Fill Width'),
        ('panel', 'Panel', 'cursor', 'Precision Select'),
        ('drag', 'Drag/Drop', 'drag', "Use Parent's Drag Settings")):
    node = op('/project1').create('containerCOMP', name + '_fixture')
    node.currentPage = page
    par = getattr(node.par, parameter)
    par.val = par.menuNames[list(par.menuLabels).index(label)]
    fixtures.append((node, label))
custom = op('/project1').create('baseCOMP', 'custom_fixture')
page = custom.appendCustomPage('User Page')
menu = page.appendMenu('Usermenu', label='User Menu')[0]
menu.menuNames = ['fillw', 'prec']
menu.menuLabels = ['Fill Width', 'Precision Select']
menu.val = 'fillw'
custom.currentPage = page
custom.openParameters()
panel = op('/project1').create('parameterCOMP', 'user_output_panel')
panel.par.op = fixtures[0][0].path
panel.par.w = 500
panel.par.h = 650
panel.openViewer()
output = op('/project1').create('opviewerTOP', 'user_output')
output.par.opviewer = panel.path
baseline = None
models = {}
stage = 0
warmups = 0
results = []


def guarded(fn):
    try:
        fn()
    except BaseException:
        (out / 'common-ui-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


def later(fn, frames=30):
    run(lambda: guarded(fn), delayFrames=frames)


def snapshot(node):
    return [(p.name, p.label, str(p.eval()), list(p.menuNames or []), list(p.menuLabels or []))
            for p in node.pars()]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def records(name):
    path = out / (name + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def check(rows, source, display):
    assert any(r['scope'] == 'choice-paint-system' and r['original'] == source and
               r['display'] == display and r['count'] for r in rows), (source, display)


def unchanged():
    for node, _ in fixtures + [(custom, '')]:
        assert snapshot(node) == models[node.path], node.path
    assert (pixels() == baseline).all(), 'User output pixels changed'


def warmup():
    global baseline, models, warmups
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup, 15)
        return
    baseline = pixels()
    models = {node.path: snapshot(node) for node, _ in fixtures + [(custom, '')]}
    next_fixture()


def next_fixture():
    if stage == len(fixtures):
        finish()
        return
    native.TDCH_SetEnabled(0)
    fixtures[stage][0].openParameters()
    later(english)


def english():
    _, word = fixtures[stage]
    check(records('english-' + str(stage)), word, word)
    unchanged()
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    _, word = fixtures[stage]
    rows = records('chinese-' + str(stage))
    check(rows, word, dictionary[word])
    unchanged()
    assert any(r['scope'] == 'choice-paint-custom' and r['original'] == 'Fill Width' and
               r['display'] == 'Fill Width' for r in rows), 'Custom menu not exercised'
    assert not any(r['scope'] in ('choice-paint-custom', 'choice-paint-output') and
                   r['original'] != r['display'] for r in rows)
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    global stage
    _, word = fixtures[stage]
    rows = records('restored-' + str(stage))
    old = [json.loads(line) for line in (out / ('chinese-' + str(stage) + '.jsonl')).read_text('utf-8').splitlines()]
    key = ('choice-paint-system', word, word)
    count = lambda values: sum(r['count'] for r in values if (r['scope'], r['original'], r['display']) == key)
    assert count(rows) > count(old), 'English did not repaint'
    unchanged()
    results.append(word)
    stage += 1
    next_fixture()


def finish():
    unchanged()
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    (out / 'common-ui-boundary.json').write_text(json.dumps(dict(
        translatedChoices=results, initializedInChinese=True, englishAfterSwitch=True,
        menuMetadataAndValuesUnchanged=True, customMenuUnchanged=True,
        userPixelsUnchanged=True, preferencesUnchanged=True), indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(warmup, 90)
