"""Exercise help view replacement, Perform, deletion and recreation."""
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
native.TDCH_HelpSourceCount.restype = ctypes.c_uint64
native.TDCH_WriteHelpText.argtypes = [ctypes.c_wchar_p]
if native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                         str(repository / 'compatibility/native-ui-v1.sig')) != 11:
    raise RuntimeError(native.TDCH_Error())
original = 'The Cache TOP stores a sequence of images into GPU memory.'
translated = 'Cache TOP 将一系列图像存储到 GPU 显存中。'
result = {'pid': os.getpid(), 'cycles': [], 'phases': []}
specimen = None
baseline = 0
cycle = 0
current = None
before_english = before_chinese = 0
op('/ui/dialogs/menu_op/launch').run('opcreate', ui.panes[0].name, 'plus', '')
op('/ui/dialogs/menu_op/panelexec1').module.valueChange(0)


def guarded(callback):
    try:
        callback()
    except BaseException:
        (out / 'help-lifecycle-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def painted(text):
    path = out / 'help-text.jsonl'
    native.TDCH_WriteHelpText(str(path))
    return sum(row['count'] for row in
        (json.loads(line) for line in path.read_text('utf-8').splitlines())
        if row['scope'] == 'paint-system' and row['display'] == text)


def phase(name):
    count = native.TDCH_HelpSourceCount()
    result['phases'].append({'cycle': cycle, 'phase': name, 'sources': count})
    return count


def begin():
    global baseline
    baseline = phase('baseline')
    assert baseline > 0, result
    create()


def create():
    global specimen, current, before_chinese
    current = {'cycle': cycle}
    before_chinese = painted(translated)
    # Only the throwaway host's built-in UI is cloned. No user process is used.
    specimen = op('/ui/dialogs/menu_op/helptext').copy(
        op('/ui/dialogs/menu_op/helptext/text1'), name='tdch_lifecycle_text')
    specimen.par.text = original
    specimen.par.w = 600
    specimen.par.h = 180
    specimen.openViewer()
    run(lambda: guarded(replace_type), delayFrames=45)


def replace_type():
    current['viewerPaintedChinese'] = painted(translated) > before_chinese
    current['viewerRegisteredSource'] = phase('viewer') > baseline
    specimen.par.type = 'string'
    run(lambda: guarded(restore_type), delayFrames=45)


def restore_type():
    current['oldSourcesReleasedAfterTypeChange'] = phase('single-line') <= baseline
    specimen.par.type = 'multiline'
    native.TDCH_SetEnabled(0)
    run(lambda: guarded(enter_perform), delayFrames=45)


def enter_perform():
    global before_english, before_chinese
    phase('multiline-restored')
    specimen.closeViewer()
    op('/perform').par.winop = specimen.path
    op('/perform').par.performance.pulse()
    before_english = painted(original)
    run(lambda: guarded(switch_chinese), delayFrames=45)


def switch_chinese():
    global before_chinese
    current['enteredPerformMode'] = bool(ui.performMode)
    current['performPaintedEnglish'] = painted(original) > before_english
    before_chinese = painted(translated)
    native.TDCH_SetEnabled(1)
    run(lambda: guarded(destroy), delayFrames=45)


def destroy():
    current['performPaintedChineseAfterSwitch'] = painted(translated) > before_chinese
    current['sourceParameterUnchanged'] = specimen.par.text.eval() == original
    phase('perform')
    ui.performMode = False
    op('/perform').par.winclose.pulse()
    specimen.destroy()
    run(lambda: guarded(after_destroy), delayFrames=45)


def after_destroy():
    global cycle
    current['sourcesReleasedAfterDestroy'] = phase('destroyed') <= baseline
    result['cycles'].append(current)
    (out / 'help-lifecycle-boundary.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    assert all(value is True for key, value in current.items() if key != 'cycle'), current
    cycle += 1
    if cycle < 2:
        create()
    else:
        (out / 'help-lifecycle-boundary.json').write_text(
            json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0)


run(lambda: guarded(begin), delayFrames=60)
