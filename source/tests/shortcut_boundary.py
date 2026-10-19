"""Exercise the real right-click popup and keyboard messages in an owned host.

No OS input. Win32 messages target only this disposable process's own windows.
"""
import ctypes as C
from ctypes import wintypes as W
import json, os, struct, sys, traceback, zlib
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
    user.GetWindowTextW(window, value, len(value))
    return value.value


def click(identifier):
    window = native.TDCH_HotkeyDialog()
    button = user.GetDlgItem(window, identifier)
    assert window and button
    user.SendMessageW(button, 0xF5, 0, 0)  # BM_CLICK on the actual button


def key(window, code, repeat=False, up=False):
    message = 0x101 if up else 0x100
    assert user.PostMessageW(window, message, code, (1 << 30) if repeat else 0)
    result = W.MSG()
    assert user.PeekMessageW(C.byref(result), window, message, message, 1)
    return result.message


def record(code):
    click(101)
    window = native.TDCH_HotkeyDialog()
    assert not user.IsWindowEnabled(user.GetDlgItem(window, 1))
    assert key(window, code) == 0
    assert key(window, code, up=True) == 0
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
        assert sum(rgb[i:i + 3] == b'\x66\xaa\xff' for i in range(0, len(rgb), 3)) > 80, 'Blue OK border not painted'
        assert sum(rgb[i:i + 3] == b'\xf4\xf4\xf4' for i in range(0, len(rgb), 3)) > 60, 'Button text not painted'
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
    assert user.GetWindowThreadProcessId(window, C.byref(pid)) == kernel.GetCurrentThreadId()
    assert pid.value == os.getpid()
    assert not user.IsWindowEnabled(native.TDCH_CommandWindow())
    assert native.TDCH_Language() == initial_language
    snapshot(window, 'shortcut-dialog')
    assert text(user.GetDlgItem(window, 101)) == ('当前：F9' if reloaded else '当前：F12')
    if reloaded:
        click(2)
        return finish()
    # Reopening must not create a second popup or lose the pending state.
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(cancel_capture)


def cancel_capture():
    window = native.TDCH_HotkeyDialog()
    click(101)
    assert key(window, 0x1B) == 0  # Escape only ends recording.
    assert key(window, 0x1B, up=True) == 0
    assert native.TDCH_HotkeyDialog() == window and text(user.GetDlgItem(window, 101)) == '当前：F12'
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
    assert key(host, 0x78) == 0 and native.TDCH_Language() != initial_language
    assert key(host, 0x78, repeat=True) == 0 and native.TDCH_Language() != initial_language
    assert key(host, 0x78, up=True) == 0
    assert key(host, 0x7B) == 0x100  # Former shortcut is passed through, not dispatched by fixture.
    assert key(host, 0x78) == 0 and native.TDCH_Language() == initial_language
    assert key(host, 0x78, up=True) == 0
    language.interactMouse(0.5, 0.5, rightClick=1)
    later(reset)


def reset():
    window = native.TDCH_HotkeyDialog()
    assert text(user.GetDlgItem(window, 101)) == '当前：F9'
    record(0x0D)  # Return can be bound without also pressing the default OK button.
    assert native.TDCH_HotkeyDialog() == window and text(user.GetDlgItem(window, 101)) == '当前：Return'
    click(102)
    assert text(user.GetDlgItem(window, 101)) == '当前：F12' and native.TDCH_Hotkey() == 0x78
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
        'reloadedSavedF9': reloaded, 'realRightClickCallback': True, 'ownedModalPopup': True,
        'dialogPixelsPainted': True, 'savedKey': native.TDCH_Hotkey(),
        'cancelAndEscapePreserveKey': not reloaded, 'resetRequiresOK': not reloaded,
        'capturedReturnDoesNotAcceptDialog': not reloaded, 'customShortcutAndRepeatChecked': not reloaded,
        'originalMenuAndPreferencesUnchanged': True, 'noOSInput': True,
    }, ensure_ascii=False, indent=2), 'utf-8')
    kernel.TerminateProcess(C.c_void_p(-1), 0)


later(initialize)
