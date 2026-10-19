"""Exercise catalog help through normal selection and cached language switches."""
import ctypes
import json
import os
from pathlib import Path
import traceback
import sys

out = Path(os.environ['TDCH_TEST_ROOT'])
repository = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
native = ctypes.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
native.TDCH_Error.restype = ctypes.c_wchar_p
native.TDCH_SetEnabled.argtypes = [ctypes.c_int]
native.TDCH_WriteHelpText.argtypes = [ctypes.c_wchar_p]
if native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                         str(repository / 'compatibility/native-ui-v1.sig')) != 11:
    raise RuntimeError(native.TDCH_Error())
sys.path.insert(0, str(repository / 'source/tools'))
from audit_dictionary import dictionary
translations = dictionary(repository / 'translations/dictionary_zh.json')
op('/ui/dialogs/menu_op/launch').run('opcreate', ui.panes[0].name, 'plus', '')
family = os.environ.get('TDCH_TEST_FAMILY', 'TOP')
assert family in ('TOP', 'CHOP', 'COMP', 'DAT', 'MAT', 'POP', 'SOP'), family
op('/ui/dialogs/menu_op/helptext').openViewer()
result = {'pid': os.getpid(), 'family': family, 'entries': []}
queue = []
position = 0
model_snapshot = {}
current = None
before_chinese = before_english = 0


def guarded(callback):
    try:
        callback()
    except BaseException:
        (out / 'op-help-catalog-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def painted(text):
    path = out / 'help-text.jsonl'
    native.TDCH_WriteHelpText(str(path))
    return sum(row['count'] for row in
        (json.loads(line) for line in path.read_text('utf-8').splitlines())
        if row['scope'] == 'paint-system' and row['display'] == text)


def prepare():
    assert op('/ui/dialogs/menu_op/current').text.strip() == family, op('/ui/dialogs/menu_op/current').text
    table = op('/ui/dialogs/menu_op/op_table')
    summaries = op('/ui/dialogs/menu_op/select_sumFromParGrabber')
    catalog = {row[0].val: row[1].val for row in summaries.rows()}
    for path in ('/ui/dialogs/menu_op/op_table',
                 '/ui/dialogs/menu_op/select_sumFromParGrabber'):
        model_snapshot[path] = op(path).text
    family_catalog = {key: value for key, value in catalog.items() if key.startswith(family + ' ')}
    result['catalogRows'] = len(family_catalog)
    result['catalogWithoutTranslation'] = [key for key, value in family_catalog.items()
                                            if value and value not in translations]
    result['catalogWithoutSourceText'] = [key for key, value in family_catalog.items() if not value]
    result['availableWithoutSourceText'] = []
    result['availableMissingFromSummaryCatalog'] = []
    result['availableWithBlankSummary'] = []
    available_labels = set()
    for index in range(1, table.numRows):
        label = table[index, 'label'].val
        original = catalog.get(family + ' ' + label)
        if table[index, 'name'].val:
            available_labels.add(label)
            if not original:
                result['availableWithoutSourceText'].append(label)
                missing = 'availableMissingFromSummaryCatalog' if family + ' ' + label not in catalog else 'availableWithBlankSummary'
                result[missing].append(label)
        if original and original in translations:
            queue.append({'index': index - 1, 'label': label,
                          'original': original, 'translation': translations[original]})
    result['availableEntries'] = len(queue)
    result['availableOperators'] = len(available_labels)
    result['catalogAbsentFromCurrentList'] = sorted(set(family_catalog).difference(
        family + ' ' + label for label in available_labels))
    assert not result['catalogWithoutTranslation'], result
    assert queue, result
    select_next()


def select_next():
    global current, before_chinese, paint_attempts
    if position == len(queue):
        finish()
        return
    current = queue[position]
    paint_attempts = 0
    before_chinese = painted(current['translation'])
    native.TDCH_SetEnabled(1)
    op('/ui/dialogs/menu_op/panelexec1').module.valueChange(current['index'])
    assert op('/ui/dialogs/menu_op/help').text == current['original'], current
    run(lambda: guarded(chinese), delayFrames=12)


def chinese():
    global before_english, paint_attempts
    current['paintedChinese'] = painted(current['translation']) > before_chinese
    if not current['paintedChinese'] and paint_attempts < 10:
        paint_attempts += 1
        run(lambda: guarded(chinese), delayFrames=12)
        return
    assert current['paintedChinese'], current
    paint_attempts = 0
    before_english = painted(current['original'])
    # Leave the selection and model unchanged: redraw must refresh the cache.
    native.TDCH_SetEnabled(0)
    run(lambda: guarded(english), delayFrames=12)


def english():
    global position, paint_attempts
    current['paintedEnglishAfterSwitch'] = painted(current['original']) > before_english
    current['helpModelUnchanged'] = op('/ui/dialogs/menu_op/help').text == current['original']
    assert current['helpModelUnchanged'], current
    if not current['paintedEnglishAfterSwitch'] and paint_attempts < 10:
        paint_attempts += 1
        run(lambda: guarded(english), delayFrames=12)
        return
    assert current['paintedEnglishAfterSwitch'] and current['helpModelUnchanged'], current
    result['entries'].append(current)
    position += 1
    select_next()


def finish():
    result['modelsUnchanged'] = all(op(path).text == text
                                    for path, text in model_snapshot.items())
    assert result['modelsUnchanged'], result
    (out / 'op-help-catalog-boundary.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0)


def select_family():
    available = op('/ui/dialogs/menu_op/select_available')
    family_index = next(index for index, row in enumerate(available.rows()) if row[0].val == family)
    # Wait for the host's initial family selection before using its own selector,
    # as the keyboard callback does. Never fabricate a translated catalog model.
    op('/ui/dialogs/menu_op/families/family').click(0, family_index)
    run(lambda: guarded(prepare), delayFrames=30)


run(lambda: guarded(select_family), delayFrames=60)
