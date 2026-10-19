"""Check factory Palette display aliases, original IDs, and user/output text."""
import ctypes as C
import json, os, traceback
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteTableText.argtypes = [C.c_wchar_p]
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(repo / 'translations/dictionary_zh.json'), str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
prefix = '@tdch-palette-v1:'
aliases = {key[len(prefix):]: value for key, value in
           json.loads((repo / 'translations/dictionary_zh.json').read_text('utf-8'))['translations'].items()
           if key.startswith(prefix)}
assert aliases
table = op('/ui/dialogs/palette/palette/list/components/tree/table')
heading = op('/ui/dialogs/palette/palette/list/treebrowser/tree/table')
data = op('/ui/dialogs/palette/palette/data')
assert table is not None and heading is not None and data is not None
models = {node.path: node.text for node in (data, table.op('alldata'), table.op('labels'),
                                          heading.op('alldata'), heading.op('labels'))}
preferences = {key: ui.preferences[key] for key in ui.preferences}
names = ['Derivative', '3DScope', 'audioAnalysis', 'moviePlayer', 'chromaKey', 'search']
values = op('/project1').create('tableDAT', 'user_values')
values.clear()
for name in names:
    values.appendRow([name])
attributes = op('/project1').create('tableDAT', 'user_attributes')
attributes.clear()
for row in (['type', '', 'label'], ['textlabel', values.path], ['fontcolor', '', '1', '1', '1', '1'],
            ['fontsize', '', '18'], ['width', '', '280'], ['height', '', '30']):
    attributes.appendRow(row)
states = op('/project1').create('tableDAT', 'user_states')
states.clear()
for state in ('default', 'rollover', 'select', 'selectrollover'):
    states.appendRow([state, attributes.path])
cells = op('/project1').create('tableDAT', 'user_cells')
cells.clear()
for name in names:
    cells.appendRow([states.path])
user = op('/project1').create('tableCOMP', 'user_table')
user.par.values = values.path
user.par.attributes = cells.path
user.par.rowattributes = ''
user.par.colattributes = ''
user.par.tableattributes = ''
user.par.tablerows = len(names)
user.par.tablecols = 1
user.par.w = 300
user.par.h = 180
user.openViewer()
table.openViewer()
heading.openViewer()
user_output = op('/project1').create('opviewerTOP', 'user_output')
user_output.par.opviewer = user.path
borrowed = op('/project1').create('opviewerTOP', 'borrowed_palette_output')
borrowed.par.opviewer = table.path
borrowed_heading = op('/project1').create('opviewerTOP', 'borrowed_heading_output')
borrowed_heading.par.opviewer = heading.path
for name in names:
    op('/project1').create('baseCOMP', name)
baseline = None
borrowed_baseline = None
heading_baseline = None
original_counts = None
result = {'aliases': len(aliases), 'palette': table.path, 'userNames': names}

def later(callback, frames=30):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'palette-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)

def pixels(view):
    view.cook(force=True)
    value = view.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()

def records(name):
    path = out / (name + '.jsonl')
    native.TDCH_WriteTableText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]

def count(rows, source, display):
    scope = 'palette-heading' if source == 'Derivative' else 'palette-component'
    return sum(row['count'] for row in rows if row['scope'] == scope and row['original'] == source and row['display'] == display)

def unchanged():
    current = {path: op(path).text for path in models}
    assert models == current, {path: {'before': models[path], 'after': current[path]} for path in models if models[path] != current[path]}
    assert [values[i, 0].val for i in range(values.numRows)] == names
    assert all(op('/project1/' + name).name == name for name in names)
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels(user_output) == baseline).all()
    assert (pixels(borrowed) == borrowed_baseline).all()
    assert (pixels(borrowed_heading) == heading_baseline).all()

def english():
    global baseline, borrowed_baseline, heading_baseline, original_counts, models
    # Opening the Palette viewer can rebuild its derived tree tables. Establish
    # the invariant after initialization, while translation is still disabled.
    models = {path: op(path).text for path in models}
    baseline = pixels(user_output)
    borrowed_baseline = pixels(borrowed)
    heading_baseline = pixels(borrowed_heading)
    rows = records('palette-english')
    visible = {row['original'] for row in rows if row['scope'] == 'palette-component' or
               (row['scope'] == 'palette-heading' and row['original'] == 'Derivative')}
    expected = set(aliases) & visible
    assert 'Derivative' in expected, 'The official Palette heading must be actually drawn'
    assert len(expected) >= 30, {'visible': sorted(visible), 'expected': sorted(expected)}
    result['availableAliases'] = sorted(expected)
    original_counts = {source: count(rows, source, source) for source in expected}
    native.TDCH_SetEnabled(1)
    later(chinese)

def chinese():
    unchanged()
    rows = records('palette-chinese')
    missing = [source for source in result['availableAliases'] if not count(rows, source, aliases[source])]
    assert not missing, missing
    assert all(row['original'] == row['display'] for row in rows if row['scope'] in ('user', 'output'))
    native.TDCH_SetEnabled(0)
    later(english_again)

def english_again():
    unchanged()
    rows = records('palette-english-again')
    assert all(count(rows, source, source) > original_counts[source] for source in result['availableAliases'])
    result.update({'translatedAndRestored': len(result['availableAliases']), 'paletteIDsAndPathsUnchanged': True,
                   'officialHeading': {'source': 'Derivative', 'display': aliases['Derivative'], 'englishRestored': True},
                   'userNamesAndTablesUnchanged': True, 'userAndBorrowedOutputPixelsUnchanged': True,
                   'preferencesUnchanged': True})
    (out / 'palette-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)

later(english, 90)
