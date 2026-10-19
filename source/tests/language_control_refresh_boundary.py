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
exec(compile(source.rsplit('later(initialize, 45)', 1)[0], str(fixture), 'exec'), globals())

native.TDCH_CommandWindow.restype = C.c_void_p
user32 = C.WinDLL('user32', use_last_error=True)
user32.RegisterWindowMessageW.argtypes = [C.c_wchar_p]
user32.PostMessageW.argtypes = [C.c_void_p, C.c_uint, C.c_size_t, C.c_ssize_t]
user32.PeekMessageW.argtypes = [C.POINTER(W.MSG), C.c_void_p, C.c_uint, C.c_uint, C.c_uint]
command = user32.RegisterWindowMessageW('TouchDesignerChinese.DisplayLanguage.v1')
assert command
original_toggle = native.TDCH_SetEnabled
attempts = 0
burst_pairs = int(os.environ.get('TDCH_TEST_LANGUAGE_BURST', '0'))
assert 0 <= burst_pairs <= 100
command_seconds = []
language_changes = 0
original_verify_metrics = verify_metrics


def send_language(value):
    global language_changes
    previous = native.TDCH_Enabled()
    started = time.perf_counter()
    window = native.TDCH_CommandWindow()
    assert window and user32.PostMessageW(window, command, int(bool(value)), 0)
    # Consume only our registered command on this owning thread. WH_GETMESSAGE
    # runs the real control handler; unrelated input messages are not touched.
    # This fences diagnostic phases before the next host frame can render.
    message = W.MSG()
    assert user32.PeekMessageW(C.byref(message), window, command, command, 1)
    assert native.TDCH_Enabled() == native.TDCH_Language() == int(bool(value))
    command_seconds.append(time.perf_counter() - started)
    language_changes += previous != int(bool(value))


def control_language(value):
    # Consecutive commands execute native refresh callbacks without waiting
    # for another frame. This covers the interpreter-lock crash regression.
    for _ in range(burst_pairs):
        send_language(0)
        send_language(1)
    send_language(value)


def verify_metrics():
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
    global attempts
    attempts += 1
    if not native.TDCH_ControlsReady():
        assert attempts < 100, 'Owned launcher did not install the language control'
        later(wait_for_control, 20)
        return
    original_toggle(0)
    native.TDCH_SetEnabled = control_language
    initialize()


later(wait_for_control, 45)
