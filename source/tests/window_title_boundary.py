"""System captions may translate; a user Window COMP with the same title must not."""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(repo / 'translations/dictionary_zh.json'),
                             str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
kernel = C.WinDLL('kernel32')
user32 = C.WinDLL('user32')
user32.GetWindowTextW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_int]
user32.IsWindowVisible.argtypes = [C.c_void_p]
user32.IsWindow.argtypes = [C.c_void_p]
Callback = C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)
user32.EnumThreadWindows.argtypes = [C.c_ulong, Callback, C.c_void_p]
preferences = {key: ui.preferences[key] for key in ui.preferences}
fixture = op('/project1').create('windowCOMP', 'custom_window_fixture')
fixture.par.title = 'Preferences'
fixture.par.winopen.pulse()
ui.openPreferences()
dialog = op('/ui/dialogs/dialog_preferences')
assert dialog is not None
source_title = dialog.par.title.eval()
assert source_title == 'Preferences'
destroyed_window = None
lifecycle = None
phases = []


def later(fn, frames=30):
    def guarded():
        try:
            fn()
        except BaseException:
            (out / 'window-title-error.txt').write_text(traceback.format_exc(), 'utf-8')
            kernel.TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def windows():
    values = []
    def visit(window, unused):
        if user32.IsWindowVisible(window):
            title = C.create_unicode_buffer(4097)
            user32.GetWindowTextW(window, title, len(title))
            values.append((window, title.value))
        return 1
    callback = Callback(visit)
    assert user32.EnumThreadWindows(kernel.GetCurrentThreadId(), callback, None)
    return values


def check(chinese, custom_title='Preferences'):
    values = windows()
    expected = '偏好设置' if chinese else 'Preferences'
    assert sum(title == expected for _, title in values) == (2 if expected == custom_title else 1), values
    assert sum(title == custom_title for _, title in values) == (2 if expected == custom_title else 1), values
    assert dialog.par.title.eval() == source_title, 'System title parameter changed'
    assert fixture.par.title.eval() == custom_title, 'User title parameter changed'
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    phases.append(dict(chinese=chinese, customTitle=custom_title, captions=[title for _, title in values]))
    return values


def chinese():
    check(True)
    native.TDCH_SetEnabled(0)
    later(english)


def english():
    check(False)
    native.TDCH_SetEnabled(1)
    later(chinese_again)


def chinese_again():
    check(True)
    fixture.par.title = 'File'
    later(user_changed)


def user_changed():
    check(True, 'File')
    dialog.par.winclose.pulse()
    later(closed)


def closed():
    assert all(title != '偏好设置' for _, title in windows())
    native.TDCH_SetEnabled(0)
    native.TDCH_SetEnabled(1)
    assert all(title != '偏好设置' for _, title in windows())
    ui.openPreferences()
    later(reopened, 60)


def reopened():
    check(True, 'File')
    native.TDCH_SetEnabled(0)
    later(english_final)


def english_final():
    global lifecycle
    check(False, 'File')
    # Owned fixture under the system root exercises actual HWND destruction,
    # while the independent user Window COMP retains the same English word.
    lifecycle = op('/ui/dialogs').create('windowCOMP', 'tdch_caption_lifecycle_fixture')
    lifecycle.par.title = 'File'
    lifecycle.par.winopen.pulse()
    native.TDCH_SetEnabled(1)
    later(lifecycle_shown)


def lifecycle_shown():
    global destroyed_window
    values = check(True, 'File')
    matches = [window for window, title in values if title == '文件']
    assert len(matches) == 1, values
    destroyed_window = matches[0]
    assert lifecycle.par.title.eval() == 'File'
    lifecycle.destroy()
    later(lifecycle_destroyed)


def lifecycle_destroyed():
    assert not user32.IsWindow(destroyed_window), 'Owned native window was not destroyed'
    native.TDCH_SetEnabled(0)
    native.TDCH_SetEnabled(1)
    assert all(title != '文件' for _, title in windows())
    check(True, 'File')
    native.TDCH_SetEnabled(0)
    later(finish)


def finish():
    check(False, 'File')
    path = out / 'captions.jsonl'
    assert native.TDCH_WriteHelpText(str(path))
    rows = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    for source, display, scope in [('Preferences', '偏好设置', 'window-title-system'),
                                   ('Preferences', 'Preferences', 'window-title-system'),
                                   ('Preferences', 'Preferences', 'window-title-user'),
                                   ('File', '文件', 'window-title-system'),
                                   ('File', 'File', 'window-title-user')]:
        assert any((r['original'], r['display'], r['scope']) == (source, display, scope) and r['count'] for r in rows)
    assert not any(r['scope'] == 'window-title-user' and r['original'] != r['display'] for r in rows)
    (out / 'window-title-boundary.json').write_text(json.dumps(dict(
        phases=phases, systemTitleParameterUnchanged=True, customTitlePreserved=True,
        englishRestored=True, closeReopenPassed=True, languageSwitchAfterDestructionPassed=True,
        preferencesUnchanged=True),
        ensure_ascii=True, indent=2), 'utf-8')
    kernel.TerminateProcess(C.c_void_p(-1), 0)


later(chinese, 90)
