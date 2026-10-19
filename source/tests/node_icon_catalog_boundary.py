"""Verify each collected node icon through real paint and a language round trip.

TDCH_TEST_NODE_ICON_CORPUS is an external reviewed JSON fixture. Select one
family with TDCH_TEST_FAMILY; run each family in a fresh private host so bounded
diagnostic groups do not overflow. No OS input or stored node-name rewrite.
"""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
assert Path(project.folder).resolve() == out
corpus = json.loads(Path(os.environ['TDCH_TEST_NODE_ICON_CORPUS']).read_text('utf-8'))
family = os.environ.get('TDCH_TEST_FAMILY', 'TOP')
cases = [row for row in corpus if row['family'] == family and row['symbol']]
assert cases
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(repo / 'translations/dictionary_zh.json'),
                             str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
network = op('/project1').create('baseCOMP', 'node_icon_cases')
network.allowCooking = False
pane = next(p for p in ui.panes if p.type == PaneType.NETWORKEDITOR)
pane.owner = network
panel = op('/project1').create('textCOMP', 'user_panel')
panel.par.text = 'File / Con / Tex'
panel.par.w = 700
panel.par.h = 80
output = op('/project1').create('opviewerTOP', 'user_output')
output.par.opviewer = panel.path
results = []
position = 0
subject = None
model = None
before = None
baseline = None


def later(function, frames=12):
    def guarded():
        try:
            function()
        except BaseException:
            (out / 'node-icon-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    return (subject.name, subject.path, subject.OPType, subject.label,
            [(par.name, par.label, str(par.mode), par.expr,
              str(par.val) if str(par.mode) == 'ParMode.CONSTANT' else None)
             for par in subject.pars()], panel.par.text.val, output.par.opviewer.val)


def counts():
    path = out / 'node-icon-paint.jsonl'
    assert native.TDCH_WriteHelpText(str(path))
    return {(row['scope'], row['original'], row['display']): row['count']
            for row in map(json.loads, path.read_text('utf-8').splitlines())}


def pixels():
    output.cook(force=True)
    image = output.numpyArray(delayed=False)
    assert image is not None and image.size and image[..., :3].max() > 0
    return image.copy()


def unchanged():
    current = snapshot()
    if current != model:
        (out / 'model-difference.json').write_text(json.dumps(
            {'case': cases[position], 'before': model, 'after': current},
            ensure_ascii=False, indent=2), 'utf-8')
    assert current == model
    assert (pixels() == baseline).all()


def next_case():
    global position, subject, model, before
    if subject is not None:
        subject.destroy()
    if position == len(cases):
        result = {'family': family, 'tested': len(results), 'cases': results,
                  'allPaintedAndRestored': True, 'modelsAndUserOutputUnchanged': True}
        (out / 'node-icon-catalog-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
        return
    before = counts()
    case = cases[position]
    subject = network.create(case['type'])
    subject.viewer = False
    subject.current = True
    subject.selected = True
    pane.homeSelected()
    model = snapshot()
    later(english)


def english():
    global before, model
    case = cases[position]
    rows = counts()
    key = ('node-icon', case['symbol'], case['symbol'])
    assert rows.get(key, 0) > before.get(key, 0), (case, 'missing original icon')
    model = snapshot()
    before = rows
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    global before
    unchanged()
    case = cases[position]
    rows = counts()
    key = ('node-icon', case['symbol'], case['display'])
    assert rows.get(key, 0) > before.get(key, 0), (case, 'missing Chinese icon')
    before = rows
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    global position
    unchanged()
    case = cases[position]
    rows = counts()
    key = ('node-icon', case['symbol'], case['symbol'])
    assert rows.get(key, 0) > before.get(key, 0), (case, 'missing restored original icon')
    results.append(case)
    position += 1
    (out / 'progress.json').write_text(json.dumps({'family': family, 'tested': position, 'total': len(cases)}), 'utf-8')
    later(next_case, 1)


def start():
    global baseline
    # Warm glyph caches before using a nonempty user-output pixel invariant.
    pixels()
    baseline = pixels()
    next_case()


later(start, 120)
