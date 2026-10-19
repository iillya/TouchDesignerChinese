"""Verify the real default save/quit action in an owned native confirmation window.

GUI-thread timers switch language and repaint the modal window. No input or
button action is sent, and the owned process is terminated after observation.
"""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
build = out.parent
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_SetEnabled.argtypes = [C.c_int]
for name in ('TDCH_WriteHelpText', 'TDCH_WriteDisplayMetrics'):
    getattr(native, name).argtypes = [C.c_wchar_p]
target = os.environ.get('TDCH_TEST_CONFIRM_TARGET', '保存并退出')
words = build / 'translations/dictionary_zh.json'
if target != '保存并退出':
    document = json.loads(words.read_text('utf-8'))
    assert document['translations']['Save & Quit'] == '保存并退出'
    document['translations']['Save & Quit'] = target
    words = out / 'long-button-words.json'
    words.write_text(json.dumps(document, ensure_ascii=False), 'utf-8')
assert native.TDCH_Initialize(str(words),
    str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
kernel, user = C.WinDLL('kernel32'), C.WinDLL('user32')
EnumProc = C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)
TimerProc = C.WINFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_size_t, C.c_ulong)
user.EnumThreadWindows.argtypes = [C.c_ulong, EnumProc, C.c_void_p]
user.GetWindowTextW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_int]
user.IsWindowVisible.argtypes = [C.c_void_p]
user.PostMessageW.argtypes = [C.c_void_p, C.c_uint, C.c_size_t, C.c_ssize_t]
user.SetTimer.argtypes = [C.c_void_p, C.c_size_t, C.c_uint, TimerProc]
user.SetTimer.restype = C.c_size_t
user.KillTimer.argtypes = [C.c_void_p, C.c_size_t]
user.RedrawWindow.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_uint]
tid = kernel.GetCurrentThreadId()
preferences = {key: ui.preferences[key] for key in ui.preferences}
ui.undo.startBlock('Default button verification')
try:
    fixture = op('/project1').create('noiseTOP', 'default_button_fixture')
finally:
    ui.undo.endBlock()
models = [(p.name, p.label, str(p.eval())) for p in fixture.pars()]
phase, ticks, phases = 0, 0, []
main_window = timer_id = None


def windows():
    values = []
    def visit(hwnd, unused):
        if user.IsWindowVisible(hwnd):
            title = C.create_unicode_buffer(4096)
            user.GetWindowTextW(hwnd, title, len(title))
            values.append((hwnd, title.value))
        return 1
    assert user.EnumThreadWindows(tid, EnumProc(visit), None)
    return values


def finish(code):
    if timer_id:
        user.KillTimer(main_window, timer_id)
    kernel.TerminateProcess(C.c_void_p(-1), code)


def tick(hwnd, message, event, when):
    global phase, ticks
    try:
        ticks += 1
        assert ticks < 60, 'Confirmation did not complete all language phases'
        confirmation = next((handle for handle, title in windows() if title == 'Confirm..'), None)
        if not confirmation:
            return
        record_path = out / ('phase-' + str(phase) + '.jsonl')
        metric_path = out / ('metrics-' + str(phase) + '.jsonl')
        assert native.TDCH_WriteHelpText(str(record_path))
        assert native.TDCH_WriteDisplayMetrics(str(metric_path))
        rows = [json.loads(line) for line in record_path.read_text('utf-8').splitlines()]
        expected = target if phase == 1 else 'Save & Quit'
        observed = [row for row in rows if row['scope'] == 'default-button-paint'
            and row['original'] == 'Save & Quit' and row['display'] == expected and row['count']]
        if not observed:
            user.RedrawWindow(confirmation, None, None, 0x185)
            return
        metrics = [json.loads(line) for line in metric_path.read_text('utf-8').splitlines()]
        relevant = [row for row in metrics if row['kind'] == 'default-button'
            and row['original'] == 'Save & Quit' and row['display'] == expected and not row['output']]
        assert relevant and all(row['required'] <= row['allocated'] + 0.05 for row in relevant), relevant
        assert models == [(p.name, p.label, str(p.eval())) for p in fixture.pars()]
        assert preferences == {key: ui.preferences[key] for key in ui.preferences}
        phases.append({'phase': phase, 'display': expected, 'widths': relevant})
        if phase == 2:
            widths = [row for item in phases for row in item['widths']]
            maximum = max(row['required'] for row in widths)
            assert all(row['allocated'] <= maximum + 64 for row in widths), widths
            assert max(row['allocated'] for row in widths) - min(row['allocated'] for row in widths) <= 1, widths
            (out / 'confirmation-button-boundary.json').write_text(json.dumps({
                'phases': phases, 'actualDefaultActionPainted': True, 'englishRestored': True,
                'buttonGlyphWidthsFit': True, 'modelAndPreferencesUnchanged': True,
                'knownRemainingTitle': 'Confirm..', 'inputSent': False,
            }, ensure_ascii=False, indent=2), 'utf-8')
            finish(0)
            return
        phase += 1
        native.TDCH_ClearDisplayRecords()
        native.TDCH_SetEnabled(phase == 1)
        user.RedrawWindow(confirmation, None, None, 0x185)
    except BaseException:
        (out / 'confirmation-button-error.txt').write_text(traceback.format_exc(), 'utf-8')
        finish(2)


timer_callback = TimerProc(tick)


def begin():
    global main_window, timer_id
    try:
        main_window = next(hwnd for hwnd, title in windows() if title.startswith('TouchDesigner'))
        native.TDCH_ClearDisplayRecords()
        timer_id = user.SetTimer(main_window, 0, 700, timer_callback)
        assert timer_id
        assert user.PostMessageW(main_window, 0x10, 0, 0)
    except BaseException:
        (out / 'confirmation-button-error.txt').write_text(traceback.format_exc(), 'utf-8')
        finish(2)


run(begin, delayFrames=120)
