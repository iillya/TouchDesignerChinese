"""Exercise popup mouse/keyboard message routing in an owned host.

No OS input. Win32 messages target only this disposable process's own windows.
"""
import ctypes as C
from ctypes import wintypes as W
import json, os, struct, sys, time, traceback, zlib
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
kernel, user, gdi = C.WinDLL('kernel32'), C.WinDLL('user32'), C.WinDLL('gdi32')
kernel.GetModuleHandleW.argtypes = [C.c_wchar_p]
kernel.GetModuleHandleW.restype = C.c_void_p
kernel.GetCurrentThreadId.restype = C.c_uint32
user.GetDlgItem.argtypes = [W.HWND, C.c_int]
user.GetDlgItem.restype = W.HWND
user.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user.SendMessageW.restype = W.LPARAM
user.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, C.POINTER(C.c_size_t)]
user.SendMessageTimeoutW.restype = W.LPARAM
user.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user.PeekMessageW.argtypes = [C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT]
user.GetWindow.argtypes = [W.HWND, W.UINT]
user.GetWindow.restype = W.HWND
user.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
user.IsWindowEnabled.argtypes = [W.HWND]
user.IsWindowVisible.argtypes = [W.HWND]
user.GetClientRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
user.GetDC.argtypes = [W.HWND]
user.GetDC.restype = W.HDC
user.ReleaseDC.argtypes = [W.HWND, W.HDC]
user.PrintWindow.argtypes = [W.HWND, W.HDC, W.UINT]
gdi.CreateCompatibleDC.argtypes = [W.HDC]
gdi.CreateCompatibleDC.restype = W.HDC
gdi.CreateDIBSection.argtypes = [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]
gdi.CreateDIBSection.restype = W.HBITMAP
gdi.SelectObject.argtypes = [W.HDC, W.HANDLE]
gdi.SelectObject.restype = W.HANDLE
gdi.DeleteObject.argtypes = [W.HANDLE]
gdi.DeleteDC.argtypes = [W.HDC]
native = module = language = None
attempts = 0
initial_language = None
models = preferences = None
reloaded = os.environ.get('TDCH_TEST_SHORTCUT_RELOAD') == '1'


def later(callback, frames=20):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'shortcut-error.txt').write_text(traceback.format_exc(), 'utf-8')
            kernel.TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def text(window):
    value = C.create_unicode_buffer(256)
    result = C.c_size_t()
    assert user.SendMessageTimeoutW(window, 0xD, len(value), C.cast(value, C.c_void_p).value,
                                    2, 1000, C.byref(result)), 'Popup text query timed out'
    return value.value


def wait_for(predicate):
    deadline = time.monotonic() + 4
    while not predicate() and time.monotonic() < deadline:
        # Service sent owner-window notifications without stealing posted
        # input from the host queue. The popup pumps its own queue.
        pending = W.MSG()
        user.PeekMessageW(C.byref(pending), None, 0, 0, 0)
        time.sleep(.001)
    assert predicate(), 'Popup worker did not respond within four seconds'


def click(identifier):
    window = native.TDCH_HotkeyDialog()
    button = user.GetDlgItem(window, identifier)
    assert window and button
    bounds = W.RECT()
    assert user.GetClientRect(button, C.byref(bounds))
    point = ((bounds.bottom // 2) << 16) | (bounds.right // 2)
    for message, buttons in ((0x201, 1), (0x202, 0)):
        assert user.PostMessageW(button, message, buttons, point)
    if identifier == 101:
        wait_for(lambda: not user.IsWindowEnabled(user.GetDlgItem(window, 1)))
    elif identifier == 102:
        wait_for(lambda: text(user.GetDlgItem(window, 101)) == '快捷键：F12')
    else:
        wait_for(lambda: not native.TDCH_HotkeyDialog())


def key(window, code, repeat=False, up=False):
    message = 0x101 if up else 0x100
    before = native.TDCH_Language()
    assert user.PostMessageW(window, message, code, (1 << 30) if repeat else 0)
    if window == native.TDCH_CommandWindow():
        # The SDK callback and Windows input queue are different threads.
        # Observe the real request instead of peeking another thread's queue.
        if user.GetWindowThreadProcessId(window, None) == kernel.GetCurrentThreadId():
            result = W.MSG()
            assert user.PeekMessageW(C.byref(result), window, message, message, 1)
        if not up and not repeat and code == native.TDCH_Hotkey():
            wait_for(lambda: native.TDCH_Language() != before)
    else:
        if not up and not repeat:
            wait_for(lambda: user.IsWindowEnabled(user.GetDlgItem(window, 1)))


def record(code):
    click(101)
    window = native.TDCH_HotkeyDialog()
    assert not user.IsWindowEnabled(user.GetDlgItem(window, 1))
    key(window, code)
    key(window, code, up=True)
    assert user.IsWindowEnabled(user.GetDlgItem(window, 1))


def snapshot(window, name):
    rect = W.RECT()
    assert user.GetClientRect(window, C.byref(rect))
    width, height = rect.right, rect.bottom
    screen = user.GetDC(window)
    memory = gdi.CreateCompatibleDC(screen)
    header = C.create_string_buffer(struct.pack('<IiiHHIIiiII', 40, width, -height, 1, 32, 0, width * height * 4, 0, 0, 0, 0))
    bits = C.c_void_p()
    bitmap = gdi.CreateDIBSection(screen, header, 0, C.byref(bits), None, 0)
    assert memory and bitmap and bits
    previous = gdi.SelectObject(memory, bitmap)
    try:
        assert user.PrintWindow(window, memory, 0)
        raw = C.string_at(bits, width * height * 4)
        rgb = bytes(channel for i in range(0, len(raw), 4) for channel in (raw[i + 2], raw[i + 1], raw[i]))
        assert sum(rgb[i:i + 3] == b'\x31\x3e\x53' for i in range(0, len(rgb), 3)) > width * 12, 'Dark title bar not painted'
        assert sum(rgb[i:i + 3] == b'\xd3\xd3\xd3' for i in range(0, len(rgb), 3)) > 60, 'Button text not painted'
        assert sum(rgb[i:i + 3] == b'\xea\xf4\xf8' for i in range(0, len(rgb), 3)) == 0, 'Old light title bar remains'
        def chunk(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
        rows = b''.join(b'\0' + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
        png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
        (out / (name + '.png')).write_bytes(png + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
    finally:
        gdi.SelectObject(memory, previous)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memory)
        user.ReleaseDC(window, screen)


def initialize():
    global native, module, language, attempts, initial_language, models, preferences
    attempts += 1
    handle = kernel.GetModuleHandleW('TDChinese.dll')
    if not handle:
        assert attempts < 50
        later(initialize)
        return
    native = C.CDLL('TDChinese.dll', handle=handle)
    native.TDCH_HotkeyDialog.restype = C.c_void_p
    native.TDCH_CommandWindow.restype = C.c_void_p
    if not native.TDCH_ControlsReady():
        assert attempts < 50
        later(initialize)
        return
    module = sys.modules['_touchdesigner_chinese_menu']
    language = module.owned_root().op('language')
    initial_language = native.TDCH_Language()
    models = {node.path: node.text for node in op('/ui/dialogs/mainmenu/menu').findChildren() if node.family == 'DAT'}
    preferences = {name: ui.preferences[name] for name in ui.preferences}
    assert native.TDCH_Hotkey() == (0x78 if reloaded else 0x7B)
    # The private desktop may not yet have an active panel at startup.
    # Open our own viewer, as the menu rendering fixture does, before using
    # SDK virtual mouse input; retain the real panel callback and assertions.
    module.owned_root().openViewer()
    later(begin_interaction, 30)


def begin_interaction():
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(opened)


def opened():
    window = native.TDCH_HotkeyDialog()
    assert window and user.IsWindowVisible(window)
    assert text(window) == '中英切换快捷键'
    assert user.GetWindow(window, 4) == native.TDCH_CommandWindow()  # GW_OWNER
    pid = W.DWORD()
    assert user.GetWindowThreadProcessId(window, C.byref(pid)) != kernel.GetCurrentThreadId()
    assert pid.value == os.getpid()
    assert native.TDCH_SdkThread() == kernel.GetCurrentThreadId()
    assert native.TDCH_UiThread() == user.GetWindowThreadProcessId(native.TDCH_CommandWindow(), None)
    assert user.GetWindowThreadProcessId(window, None) != native.TDCH_UiThread()
    assert user.IsWindowEnabled(native.TDCH_CommandWindow())
    assert native.TDCH_Language() == initial_language
    snapshot(window, 'shortcut-dialog')
    assert text(user.GetDlgItem(window, 101)) == ('快捷键：F9' if reloaded else '快捷键：F12')
    if reloaded:
        click(2)
        return finish()
    # Reopening must not create a second popup or lose the pending state.
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(cancel_capture)


def cancel_capture():
    window = native.TDCH_HotkeyDialog()
    click(101)
    key(window, 0x1B)  # Escape only ends recording.
    key(window, 0x1B, up=True)
    assert native.TDCH_HotkeyDialog() == window and text(user.GetDlgItem(window, 101)) == '快捷键：F12'
    record(0x78)
    assert native.TDCH_Hotkey() == 0x7B and native.TDCH_Language() == initial_language
    click(2)
    assert not native.TDCH_HotkeyDialog() and user.IsWindowEnabled(native.TDCH_CommandWindow())
    assert native.TDCH_Hotkey() == 0x7B and not (out / 'hotkeys.ini').exists()
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(save_custom)


def save_custom():
    record(0x78)
    click(1)
    assert not native.TDCH_HotkeyDialog() and native.TDCH_Hotkey() == 0x78
    assert 'ToggleVirtualKey=120' in (out / 'hotkeys.ini').read_text('ascii')
    host = native.TDCH_CommandWindow()
    key(host, 0x78)
    assert native.TDCH_Language() != initial_language
    key(host, 0x78, repeat=True)
    assert native.TDCH_Language() != initial_language
    key(host, 0x78, up=True)
    key(host, 0x78)
    assert native.TDCH_Language() == initial_language
    key(host, 0x78, up=True)
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(reset)


def reset():
    window = native.TDCH_HotkeyDialog()
    assert text(user.GetDlgItem(window, 101)) == '快捷键：F9'
    record(0x0D)  # Return can be bound without also pressing the default OK button.
    assert native.TDCH_HotkeyDialog() == window and text(user.GetDlgItem(window, 101)) == '快捷键：Return'
    click(102)
    assert text(user.GetDlgItem(window, 101)) == '快捷键：F12' and native.TDCH_Hotkey() == 0x78
    click(1)
    assert not native.TDCH_HotkeyDialog() and native.TDCH_Hotkey() == 0x7B
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(final_save)


def final_save():
    record(0x78)
    click(1)
    assert native.TDCH_Hotkey() == 0x78
    finish()


def finish():
    assert user.IsWindowEnabled(native.TDCH_CommandWindow())
    assert native.TDCH_Language() == initial_language
    assert models == {node.path: node.text for node in op('/ui/dialogs/mainmenu/menu').findChildren() if node.family == 'DAT'}
    assert preferences == {name: ui.preferences[name] for name in ui.preferences}
    assert module.verify_layout()
    (out / 'shortcut-boundary.json').write_text(json.dumps({
        'reloadedSavedF9': reloaded, 'realRightClickCallback': True, 'independentPopupThread': True,
        'sdkThread': native.TDCH_SdkThread(), 'windowsThread': native.TDCH_UiThread(),
        'hostVersion': str(app.version), 'hostBuild': str(app.build),
        'hostRemainsEnabled': True,
        'dialogPixelsPainted': True, 'savedKey': native.TDCH_Hotkey(),
        'cancelAndEscapePreserveKey': not reloaded, 'resetRequiresOK': not reloaded,
        'capturedReturnDoesNotAcceptDialog': not reloaded, 'customShortcutAndRepeatChecked': not reloaded,
        'queuedMouseDispatchedByPopupThread': True, 'osInputUsed': False,
        'originalMenuAndPreferencesUnchanged': True, 'noOSInput': True,
    }, ensure_ascii=False, indent=2), 'utf-8')
    kernel.TerminateProcess(C.c_void_p(-1), 0)


later(initialize)
