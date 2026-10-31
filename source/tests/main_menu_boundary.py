"""Walk all four actual main-menu lists using SDK view state, without commands.

Check display translation and English restoration, menu commands/shortcuts,
preferences and pixels of a user's reference to the system menu.
"""
import ctypes as C
import json, os, sys, traceback
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from audit_dictionary import dictionary
build = out.parent
translations = dictionary(build / 'translations/dictionary_zh.json')
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteTableText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'), str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
menu = op('/ui/dialogs/mainmenu/menu/dropdown/list/list')
selector = op('/ui/dialogs/mainmenu/menu/dropDef')
assert menu and selector
menu.openViewer()
output = op('/project1').create('opviewerTOP', 'borrowed_menu_output')
output.par.opviewer = menu.path
# Populate a real dynamic Undo label through the supported SDK. Never invoke
# the menu command; the named block belongs only to this disposable project.
ui.undo.startBlock('Create noiseTOP')
try:
    op('/project1').create('noiseTOP', 'undo_fixture')
finally:
    ui.undo.endBlock()
preferences = {key: ui.preferences[key] for key in ui.preferences}
index = 0
warmups = 0
before = {}
baseline = None
model = None
labels = []
results = []


def translation(label):
    if label in translations:
        return translations[label]
    for prefix in ('Undo', 'Redo'):
        if label.startswith(prefix + ' ') and prefix in translations:
            return translations[prefix] + label[len(prefix):]
    return None


def later(callback, frames=20):
    def guarded():
        try: callback()
        except BaseException:
            (out / 'main-menu-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def records(name):
    path = out / (str(index) + '-' + name + '.jsonl')
    assert native.TDCH_WriteTableText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def count(rows, source, display):
    return sum(row['count'] for row in rows if row['scope'] == 'system' and row['original'] == source and row['display'] == display)


def pixels():
    output.cook(force=True)
    image = output.numpyArray(delayed=False)
    assert image is not None and image.size and image[..., :3].max() > 0
    return image.copy()


def select():
    global warmups
    native.TDCH_SetEnabled(0)
    selector.par.Select = index
    warmups = 0
    later(warmup)


def warmup():
    global warmups
    pixels()
    warmups += 1
    later(english if warmups >= 4 else warmup)


def english():
    global model, baseline, labels, before
    data = selector.op('item' + str(index))
    model = data.text
    labels = [row[0].val for row in data.rows()[1:] if row[0].val != '---']
    baseline = pixels()
    rows = records('english')
    assert all(count(rows, label, label) for label in labels), (index, labels, rows)
    before = {label: count(rows, label, label) for label in labels}
    native.TDCH_SetEnabled(1)
    later(chinese)


def unchanged():
    assert selector.op('item' + str(index)).text == model
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels() == baseline).all()


def chinese():
    unchanged()
    rows = records('chinese')
    expected = {label: translation(label) for label in labels if translation(label)}
    assert len(expected) == len(labels), sorted(set(labels) - set(expected))
    assert all(count(rows, source, display) for source, display in expected.items()), (index, expected, rows)
    if index == 3:
        assert {'Learn TouchDesigner', 'Operator Help', 'About TouchDesigner'} <= expected.keys(), expected
    assert all(row['original'] == row['display'] for row in rows if row['scope'] == 'output')
    results.append({'menu': index, 'translated': expected, 'missingDictionary': sorted(set(labels) - set(expected))})
    native.TDCH_SetEnabled(0)
    later(restored)


def restored():
    global index
    unchanged()
    rows = records('restored')
    assert all(count(rows, source, source) > before[source] for source in labels)
    index += 1
    if index < 4:
        later(select)
        return
    (out / 'main-menu-boundary.json').write_text(json.dumps({'menus': results,
        'commandsAndShortcutsUnchanged': True, 'preferencesUnchanged': True,
        'borrowedOutputPixelsUnchanged': True, 'englishRestored': True}, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(select, 45)
