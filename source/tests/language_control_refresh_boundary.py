"""Check cached parameter redraw through the real language control message.

Use an owned launcher process on the runner's separate desktop. No OS mouse or
keyboard input is sent. Walk eight parameter pages with the same model, output,
font-width and English-restoration assertions as the direct toggle fixture.
"""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import time

fixture = Path(os.environ['TDCH_TEST_SCRIPT']).with_name('font_layout_boundary.py')
source = fixture.read_text('utf-8')
assert source.endswith('later(initialize, 45)\n')
user32 = C.WinDLL('user32', use_last_error=True)
user32.RegisterWindowMessageW.argtypes = [C.c_wchar_p]
user32.PostMessageW.argtypes = [C.c_void_p, C.c_uint, C.c_size_t, C.c_ssize_t]
user32.PeekMessageW.argtypes = [C.POINTER(W.MSG), C.c_void_p, C.c_uint, C.c_uint, C.c_uint]
user32.GetWindowThreadProcessId.argtypes = [C.c_void_p, C.c_void_p]
kernel32 = C.WinDLL('kernel32')
kernel32.GetCurrentThreadId.restype = W.DWORD
kernel32.GetModuleHandleW.argtypes = [C.c_wchar_p]
kernel32.GetModuleHandleW.restype = C.c_void_p
command = user32.RegisterWindowMessageW('TouchDesignerChinese.DisplayLanguage.v1')
assert command
attempts = 0
burst_pairs = int(os.environ.get('TDCH_TEST_LANGUAGE_BURST', '0'))
assert 0 <= burst_pairs <= 100
command_seconds = []
language_changes = 0


def send_language(value):
    global language_changes
    previous = native.TDCH_Enabled()
    started = time.perf_counter()
    window = native.TDCH_CommandWindow()
    assert window and user32.PostMessageW(window, command, int(bool(value)), 0)
    # Pump only when this SDK callback owns the target Windows input queue.
    # Otherwise let its actual owner consume the request independently.
    # The launcher fixture separately checks natural frame-end polling.
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if user32.GetWindowThreadProcessId(window, None) == kernel32.GetCurrentThreadId():
            message = W.MSG()
            while user32.PeekMessageW(C.byref(message), window, command, command, 1):
                pass
        native.TDCH_PollControls()
        if native.TDCH_Enabled() == native.TDCH_Language() == int(bool(value)):
            break
        time.sleep(.001)
    assert native.TDCH_Enabled() == native.TDCH_Language() == int(bool(value)), {
        'requested': int(bool(value)), 'enabled': native.TDCH_Enabled(),
        'desired': native.TDCH_Language(), 'sdkThread': native.TDCH_SdkThread(),
        'windowsThread': user32.GetWindowThreadProcessId(window, None),
        'currentThread': kernel32.GetCurrentThreadId(),
    }
    command_seconds.append(time.perf_counter() - started)
    language_changes += previous != int(bool(value))


def control_language(value):
    # Consecutive commands execute native refresh callbacks without waiting
    # for another frame. This covers the interpreter-lock crash regression.
    for _ in range(burst_pairs):
        send_language(0)
        send_language(1)
    send_language(value)


def verify_control_metrics():
    original_verify_metrics()
    elapsed = sorted(command_seconds)
    assert elapsed and language_changes >= len(pages) * 2
    (out / 'language-control-refresh.json').write_text(json.dumps({
        'pages': len(pages), 'burstPairsPerPhase': burst_pairs,
        'commands': len(elapsed), 'languageChanges': language_changes,
        'medianCommandMs': elapsed[len(elapsed) // 2] * 1000,
        'p95CommandMs': elapsed[min(len(elapsed) - 1, int(len(elapsed) * 0.95))] * 1000,
        'maximumCommandMs': elapsed[-1] * 1000,
        'nativeLayoutAndEnglishRestorationPassed': True,
    }, indent=2), 'utf-8')


def wait_for_control():
    global attempts, original_verify_metrics
    attempts += 1
    handle = kernel32.GetModuleHandleW('TDChinese.dll')
    attached = C.CDLL('TDChinese.dll', handle=handle) if handle else None
    if not attached or not attached.TDCH_ControlsReady():
        assert attempts < 100, 'Owned launcher did not install the language control'
        run(wait_for_control, delayFrames=20)
        return
    # The shared direct-toggle fixture initializes native hooks. Execute it only
    # after the launcher has selected its real SDK frame, never in project onStart.
    exec(compile(source.rsplit('later(initialize, 45)', 1)[0], str(fixture), 'exec'), globals())
    native.TDCH_CommandWindow.restype = C.c_void_p
    original_verify_metrics = verify_metrics
    globals()['verify_metrics'] = verify_control_metrics
    native.TDCH_SetEnabled(0)
    native.TDCH_SetEnabled = control_language
    initialize()


run(wait_for_control, delayFrames=45)
