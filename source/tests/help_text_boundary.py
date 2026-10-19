"""Check OP Create help display paragraphs and identical user text/output."""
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
native.TDCH_WriteHelpText.argtypes = [ctypes.c_wchar_p]
if native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                         str(repository / 'compatibility/native-ui-v1.sig')) != 11:
    raise RuntimeError(native.TDCH_Error())

add = 'The Add TOP composites the input images together by adding the pixel values.'
analyze = ('The Analyze TOP takes any image and determines various characteristics of it, '
           'such as the average pixel color, or the pixel with the maximum luminance.')
add_zh = 'Add TOP 将输入图像的像素值相加，合成为一幅图像。'
analyze_zh = 'Analyze TOP 分析图像的各项特征，例如平均像素颜色或亮度最大的像素。'
op('/ui/dialogs/menu_op/launch').run('opcreate', ui.panes[0].name, 'plus', '')
user = op('/project1').copy(op('/ui/dialogs/menu_op/helptext/text1'), name='user_text')
user.par.text = add
user.par.w = 600
user.par.h = 180
user.openViewer()
op('/ui/dialogs/menu_op/helptext').openViewer()
user_output = op('/project1').create('opviewerTOP', 'user_output')
user_output.par.opviewer = user.path
borrowed_output = op('/project1').create('opviewerTOP', 'borrowed_help_output')
borrowed_output.par.opviewer = '/ui/dialogs/menu_op/helptext/text1'
original_summary = op('/ui/dialogs/menu_op/select_sumFromParGrabber').text
original_table = op('/ui/dialogs/menu_op/op_table').text
result = {'pid': os.getpid()}
warmups = 0
baseline = {}
before_perform = 0


def guarded(callback):
    try:
        callback()
    except BaseException:
        (out / 'help-text-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def select(index):
    op('/ui/dialogs/menu_op/panelexec1').module.valueChange(index)


def records(filename):
    path = out / filename
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def images():
    images = {}
    for name, source in (('user', user_output), ('borrowed', borrowed_output)):
        source.cook(force=True)
        pixels = source.numpyArray(delayed=False)
        if pixels is None or not pixels.size:
            raise RuntimeError('No pixels: ' + name)
        images[name] = pixels.copy()
    return images


def begin():
    select(0)
    run(lambda: guarded(warmup), delayFrames=30)


def warmup():
    global warmups
    images()
    warmups += 1
    if warmups < 4:
        run(lambda: guarded(warmup), delayFrames=15)
    else:
        rows = records('first-chinese.jsonl')
        result['addPaintedChinese'] = any(row['scope'] == 'paint-system'
            and row['display'] == add_zh for row in rows)
        native.TDCH_SetEnabled(0)
        select(1)
        run(lambda: guarded(english), delayFrames=45)


def english():
    global baseline
    assert op('/ui/dialogs/menu_op/help').text == analyze
    baseline = images()
    rows = records('english.jsonl')
    result['analyzePaintedEnglish'] = any(row['scope'] == 'paint-system'
        and row['display'] == analyze for row in rows)
    result['englishPaintsBeforeCachedSwitch'] = sum(row['count'] for row in rows
        if row['scope'] == 'paint-system' and row['display'] == analyze)
    native.TDCH_SetEnabled(1)
    run(lambda: guarded(cached_chinese), delayFrames=45)


def cached_chinese():
    rows = records('cached-chinese.jsonl')
    result['cachedTextChangedToChinese'] = any(row['scope'] == 'paint-system'
        and row['display'] == analyze_zh for row in rows)
    result['cachedSwitchPreservedModel'] = op('/ui/dialogs/menu_op/help').text == analyze
    native.TDCH_SetEnabled(0)
    run(lambda: guarded(cached_english), delayFrames=30)


def cached_english():
    rows = records('cached-english.jsonl')
    count = sum(row['count'] for row in rows if row['scope'] == 'paint-system' and row['display'] == analyze)
    result['cachedTextReturnedToEnglish'] = count > result.pop('englishPaintsBeforeCachedSwitch')
    native.TDCH_SetEnabled(1)
    select(0)
    run(lambda: guarded(return_analyze), delayFrames=30)


def return_analyze():
    select(1)
    run(lambda: guarded(before_perform_phase), delayFrames=45)


def before_perform_phase():
    global before_perform
    pixels = images()
    for name, source in (('user', user_output), ('borrowed', borrowed_output)):
        source.save(str(out / (name + '-help.png')))
        result[name + 'PixelsUnchanged'] = bool((pixels[name] == baseline[name]).all())
        result[name + 'PixelsVisible'] = bool(pixels[name][..., :3].max() > 0)
    rows = records('help-text.jsonl')
    result.update({
        'analyzePaintedChinese': any(row['scope'] == 'paint-system' and row['display'] == analyze_zh for row in rows),
        'userPaintedEnglish': any(row['scope'] == 'paint-user' and row['display'] == add for row in rows),
        'userNeverPaintedChinese': not any(row['scope'] == 'paint-user' and row['display'] in (add_zh, analyze_zh) for row in rows),
        'outputNeverPaintedChinese': not any(row['scope'] == 'paint-output' and row['display'] in (add_zh, analyze_zh) for row in rows),
        'userModelUnchanged': user.par.text.eval() == add,
        'helpModelUnchanged': op('/ui/dialogs/menu_op/help').text == analyze,
        'helpParameterUnchanged': op('/ui/dialogs/menu_op/helptext/text1').par.text.eval() == analyze,
        'summaryUnchanged': op('/ui/dialogs/menu_op/select_sumFromParGrabber').text == original_summary,
        'creationTableUnchanged': op('/ui/dialogs/menu_op/op_table').text == original_table,
    })
    before_perform = sum(row['count'] for row in rows
        if row['scope'] == 'paint-user' and row['display'] == add)
    user.closeViewer()
    op('/perform').par.winop = user.path
    op('/perform').par.performance.pulse()
    native.TDCH_SetEnabled(0)
    run(lambda: guarded(switch_in_perform), delayFrames=30)


def switch_in_perform():
    result['enteredPerformMode'] = bool(ui.performMode)
    native.TDCH_SetEnabled(1)
    run(lambda: guarded(finish), delayFrames=45)


def finish():
    rows = records('perform-help-text.jsonl')
    count = sum(row['count'] for row in rows if row['scope'] == 'paint-user' and row['display'] == add)
    result['performPaintedEnglish'] = count > before_perform
    result['performNeverPaintedChinese'] = not any(row['scope'] == 'paint-user'
        and row['display'] in (add_zh, analyze_zh) for row in rows)
    result['performPreservedUserModel'] = user.par.text.eval() == add
    (out / 'help-text-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    assert all(value is True for key, value in result.items() if key != 'pid'), result
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0)


run(lambda: guarded(begin), delayFrames=60)
