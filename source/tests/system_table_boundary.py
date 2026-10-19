"""Check actual system menus and a user table without changing menu models."""
import ctypes
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repository = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
native = ctypes.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
native.TDCH_Error.restype = ctypes.c_wchar_p
native.TDCH_SetEnabled.argtypes = [ctypes.c_int]
for name in ('TDCH_WriteTableText', 'TDCH_WritePanelLifecycle'):
    getattr(native, name).argtypes = [ctypes.c_wchar_p]
for name in ('TDCH_TableTextCallCount', 'TDCH_TableReplacementCount', 'TDCH_TableDrawCount',
             'TDCH_TableInitializationCount'):
    getattr(native, name).restype = ctypes.c_uint64
if native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                         str(repository / 'compatibility/native-ui-v1.sig')) != 11:
    raise RuntimeError(native.TDCH_Error())

menu = op('/ui/dialogs/mainmenu/menu/group')
data = op('/ui/dialogs/mainmenu/menu/in1')
if menu is None or data is None:
    raise RuntimeError('System menu structure not available for this test')
original_menu_data = data.text
values = op('/project1').create('tableDAT', 'user_values')
values.clear()
user_words = ('File', 'Edit', 'Save', 'Undo Create noiseTOP', 'Redo Create noiseTOP')
for word in user_words:
    values.appendRow([word])
attributes = op('/project1').create('tableDAT', 'user_attributes')
attributes.clear()
attributes.appendRow(['type', '', 'label'])
attributes.appendRow(['textlabel', values.path])
attributes.appendRow(['fontcolor', '', '1', '1', '1', '1'])
attributes.appendRow(['fontsize', '', '18'])
attributes.appendRow(['width', '', '280'])
attributes.appendRow(['height', '', '30'])
states = op('/project1').create('tableDAT', 'user_states')
states.clear()
for state in ('default', 'rollover', 'select', 'selectrollover'):
    states.appendRow([state, attributes.path])
cells = op('/project1').create('tableDAT', 'user_cells')
cells.clear()
for unused in range(len(user_words)):
    cells.appendRow([states.path])
original_attributes = attributes.text
original_states = states.text
original_cells = cells.text
user_table = op('/project1').create('tableCOMP', 'user_table')
user_table.par.values = values.path
user_table.par.attributes = cells.path
user_table.par.rowattributes = ''
user_table.par.colattributes = ''
user_table.par.tableattributes = ''
user_table.par.tablerows = len(user_words)
user_table.par.tablecols = 1
user_table.par.w = 300
user_table.par.h = 200
user_table.openViewer()
menu.openViewer()
viewer = op('/project1').create('opviewerTOP', 'user_table_output')
viewer.par.opviewer = user_table.path
borrowed_viewer = op('/project1').create('opviewerTOP', 'borrowed_system_output')
borrowed_viewer.par.opviewer = menu.path
result = {'pid': os.getpid(), 'systemMenu': menu.path}
baseline = None
borrowed_baseline = None
before_perform = {}
warmup_count = 0


def guarded(callback):
    try:
        callback()
    except BaseException:
        (out / 'system-table-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def image(source=viewer):
    source.cook(force=True)
    pixels = source.numpyArray(delayed=False)
    if pixels is None or not pixels.size:
        raise RuntimeError('User table output has no pixels')
    return pixels.copy()


def warmup():
    global warmup_count
    image()
    image(borrowed_viewer)
    warmup_count += 1
    if warmup_count < 4:
        run(lambda: guarded(warmup), delayFrames=15)
    else:
        native.TDCH_SetEnabled(0)
        run(lambda: guarded(capture_english), delayFrames=30)


def snapshot(filename):
    path = out / filename
    native.TDCH_WriteTableText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def direct_counts(records):
    return {word: sum(row['count'] for row in records if row['scope'] == 'user'
                and row['original'] == word and row['display'] == word)
            for word in user_words}


def capture_english():
    global baseline, borrowed_baseline
    baseline = image()
    borrowed_baseline = image(borrowed_viewer)
    viewer.save(str(out / 'user-table-english.png'))
    borrowed_viewer.save(str(out / 'borrowed-menu-english.png'))
    records = snapshot('english-phase.jsonl')
    result['systemEnglishPaintCount'] = sum(row['count'] for row in records
        if row['scope'] == 'system' and row['original'] == 'File' and row['display'] == 'File')
    result['systemChineseCountBeforeSwitch'] = sum(row['count'] for row in records
        if row['scope'] == 'system' and row['original'] == 'File' and row['display'] == '文件')
    native.TDCH_SetEnabled(1)
    run(lambda: guarded(enter_perform), delayFrames=60)


def enter_perform():
    global before_perform
    pixels = image()
    borrowed_pixels = image(borrowed_viewer)
    viewer.save(str(out / 'user-table-chinese.png'))
    borrowed_viewer.save(str(out / 'borrowed-menu-chinese.png'))
    result.update({
        'userOutputPixelsUnchanged': bool((pixels == baseline).all()),
        'userOutputHasVisibleContent': bool(pixels[..., :3].max() > 0),
        'borrowedSystemOutputPixelsUnchanged': bool((borrowed_pixels == borrowed_baseline).all()),
        'borrowedSystemOutputHasVisibleContent': bool(borrowed_pixels[..., :3].max() > 0),
    })
    before_perform = direct_counts(snapshot('before-perform.jsonl'))
    user_table.closeViewer()
    op('/perform').par.winop = user_table.path
    op('/perform').par.performance.pulse()
    run(lambda: guarded(switch_in_perform), delayFrames=60)


def switch_in_perform():
    result['enteredPerformMode'] = bool(ui.performMode)
    native.TDCH_SetEnabled(0)
    user_table.par.w = 310
    run(lambda: guarded(return_chinese), delayFrames=30)


def return_chinese():
    native.TDCH_SetEnabled(1)
    user_table.par.w = 320
    run(lambda: guarded(finish), delayFrames=60)


def finish():
    records = snapshot('table-text.jsonl')
    native.TDCH_WritePanelLifecycle(str(out / 'panel-lifecycle.tsv'))
    perform_counts = direct_counts(records)
    result.update({
        'systemMenuDataUnchanged': data.text == original_menu_data,
        'userValuesUnchanged': [values[i, 0].val for i in range(values.numRows)] == list(user_words),
        'userAttributeDataUnchanged': attributes.text == original_attributes and states.text == original_states
                                      and cells.text == original_cells,
        'systemMenuTranslated': any(row['scope'] == 'system' and row['original'] == 'File'
                                    and row['display'] == '文件' for row in records),
        'systemMenuPaintsAfterSwitch': sum(row['count'] for row in records if row['scope'] == 'system'
            and row['original'] == 'File' and row['display'] == '文件') > result['systemChineseCountBeforeSwitch'],
        'userTablePaintsOriginal': all(any(row['scope'] == 'user' and row['original'] == word
                                     and row['display'] == word for row in records)
                                     for word in user_words),
        'allUserAndOutputTextsUnchanged': all(row['original'] == row['display']
            for row in records if row['scope'] in ('user', 'output')),
        'userPerformPaintsOriginalAfterSwitch': all(perform_counts[word] > before_perform[word]
                                               for word in before_perform),
        'tableCalls': native.TDCH_TableTextCallCount(),
        'tableReplacements': native.TDCH_TableReplacementCount(),
        'tableDraws': native.TDCH_TableDrawCount(),
        'tableInitializations': native.TDCH_TableInitializationCount(),
    })
    (out / 'system-table-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    good = all(result[key] for key in ('systemMenuDataUnchanged', 'userValuesUnchanged', 'userAttributeDataUnchanged',
        'systemMenuTranslated', 'systemMenuPaintsAfterSwitch', 'systemEnglishPaintCount',
        'userTablePaintsOriginal', 'allUserAndOutputTextsUnchanged',
        'userOutputPixelsUnchanged', 'userOutputHasVisibleContent', 'borrowedSystemOutputPixelsUnchanged',
        'borrowedSystemOutputHasVisibleContent', 'enteredPerformMode', 'userPerformPaintsOriginalAfterSwitch',
        'tableCalls', 'tableReplacements'))
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if good else 3)


run(lambda: guarded(warmup), delayFrames=60)
