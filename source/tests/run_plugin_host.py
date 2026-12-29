"""Run a project-local plugin on a private desktop, preserving global plugins."""
import sys
sys.dont_write_bytecode = True
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import shutil
import tempfile
import threading
import time
from run_host import launch, make_project


def observe_dialogs(root, stopped, launcher=False, library='TDChinesePlugin.dll'):
    user = C.WinDLL('user32', use_last_error=True)
    user.OpenDesktopW.argtypes = [W.LPCWSTR, W.DWORD, W.BOOL, W.DWORD]
    user.OpenDesktopW.restype = W.HANDLE
    user.CloseDesktop.argtypes = [W.HANDLE]
    user.SetThreadDesktop.argtypes = [W.HANDLE]
    user.GetThreadDesktop.argtypes = [W.DWORD]
    user.GetThreadDesktop.restype = W.HANDLE
    kernel = C.WinDLL('kernel32')
    previous_desktop = user.GetThreadDesktop(kernel.GetCurrentThreadId())
    callback_type = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    user.EnumDesktopWindows.argtypes = [W.HANDLE, callback_type, W.LPARAM]
    user.EnumChildWindows.argtypes = [W.HWND, callback_type, W.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
    user.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
    user.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
    user.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, C.POINTER(C.c_size_t)]
    user.IsWindowVisible.argtypes = [W.HWND]
    records, clicked = [], set()
    def text(window, cls=False):
        buffer = C.create_unicode_buffer(4096)
        (user.GetClassNameW if cls else user.GetWindowTextW)(window, buffer, len(buffer))
        if not cls and not buffer.value:
            # 33230 uses SysLink content rather than a window caption for the
            # plugin path. Read only owned-dialog text; never allow by title.
            received = C.c_size_t()
            user.SendMessageTimeoutW(window, 0xD, len(buffer), C.addressof(buffer),
                                     2, 200, C.byref(received))
        return buffer.value
    while not stopped.wait(.25):
        receipt = root / 'process.json'
        if not receipt.is_file():
            continue
        try:
            info = json.loads(receipt.read_text('utf-8'))
        except (OSError, ValueError):
            continue
        desktop = user.OpenDesktopW(info['desktop'], 0, False, 0x1ff)
        if not desktop:
            continue
        # Bind only this worker to the owned desktop, never SwitchDesktop or
        # select the user's input desktop. SysLink messages need this context.
        if not user.SetThreadDesktop(desktop):
            user.CloseDesktop(desktop)
            continue
        owners = {info['pid']}
        request = root / 'project-switch-request.json'
        if request.is_file():
            try:
                owners.add(json.loads(request.read_text('utf-8'))['pid'])
            except (ValueError, KeyError):
                pass
        if launcher or (root / 'project-switch-request.json').is_file():
            # The starter remains alive in --wait mode. Only its direct host
            # child belongs to this test; never accept another user's prompt.
            class Entry(C.Structure):
                _fields_ = [('size', W.DWORD), ('uses', W.DWORD), ('pid', W.DWORD),
                    ('heap', C.c_size_t), ('module', W.DWORD), ('threads', W.DWORD),
                    ('parent', W.DWORD), ('priority', W.LONG), ('flags', W.DWORD), ('name', W.WCHAR * 260)]
            kernel = C.WinDLL('kernel32')
            kernel.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]
            kernel.CreateToolhelp32Snapshot.restype = W.HANDLE
            kernel.Process32FirstW.argtypes = [W.HANDLE, C.POINTER(Entry)]
            kernel.Process32NextW.argtypes = [W.HANDLE, C.POINTER(Entry)]
            kernel.CloseHandle.argtypes = [W.HANDLE]
            snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
            if snapshot != C.c_void_p(-1).value:
                entry = Entry(size=C.sizeof(Entry))
                more = kernel.Process32FirstW(snapshot, C.byref(entry))
                while more:
                    if entry.parent in owners and entry.name.lower() == 'touchdesigner.exe':
                        owners.add(entry.pid)
                    more = kernel.Process32NextW(snapshot, C.byref(entry))
                kernel.CloseHandle(snapshot)
        def inspect(window, unused):
            pid = W.DWORD()
            user.GetWindowThreadProcessId(window, C.byref(pid))
            if pid.value not in owners or not user.IsWindowVisible(window):
                return True
            children = []
            def child(handle, unused):
                children.append({'handle': int(handle), 'class': text(handle, True), 'text': text(handle)})
                return True
            user.EnumChildWindows(window, callback_type(child), 0)
            title, cls = text(window), text(window, True)
            record = {'handle': int(window), 'class': cls, 'title': title, 'children': children}
            if record not in records:
                records.append(record)
                (root / 'owned-windows.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), 'utf-8')
            content = title + '\n' + '\n'.join(c['text'] for c in children)
            expected_path = (root / 'Plugins/TouchDesignerChinese' / library).as_posix()
            if cls == '#32770' and title == 'New Plugin Detected' and expected_path in content:
                for button in children:
                    caption = button['text'].replace('&', '').strip()
                    if button['class'] == 'Button' and caption in ('Yes', 'Allow', 'Load', 'OK', '确定', '是(Y)', '允许') and button['handle'] not in clicked:
                        result = C.c_size_t()
                        user.SendMessageTimeoutW(button['handle'], 0xF5, 0, 0, 2, 1000, C.byref(result))
                        clicked.add(button['handle'])
                        (root / 'plugin-confirmation.json').write_text(json.dumps({
                            'processId': pid.value, 'plugin': expected_path,
                            'nativeDialogMessageOnly': True, 'systemInputUsed': False}), 'utf-8')
            return True
        try:
            user.EnumDesktopWindows(desktop, callback_type(inspect), 0)
        finally:
            user.SetThreadDesktop(previous_desktop)
            user.CloseDesktop(desktop)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--installation', type=Path, required=True)
    parser.add_argument('--script', type=Path, default=Path(__file__).with_name('plugin_boundary.py'))
    parser.add_argument('--timeout', type=int, default=100)
    parser.add_argument('--launcher', type=Path)
    parser.add_argument('--language', choices=['0', '1'])
    parser.add_argument('--hotkey', type=int)
    parser.add_argument('--invalid-profile', action='store_true')
    parser.add_argument('--missing-core', action='store_true')
    parser.add_argument('--dll-name', default='TDChinesePlugin.dll')
    parser.add_argument('--no-launcher-wait', action='store_true')
    args = parser.parse_args()
    if Path(args.dll_name).name != args.dll_name or not args.dll_name.lower().endswith('.dll'):
        raise ValueError('Use a DLL basename only')
    root = args.root.resolve()
    if root.exists() or not root.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError('Use a fresh TEMP fixture')
    plugin = root / 'Plugins/TouchDesignerChinese'
    plugin.mkdir(parents=True)
    for name in ['TDChinesePlugin.dll', 'TDChinese.dll', 'translations/dictionary_zh.json',
                 'compatibility/native-ui-v1.sig', 'compatibility/palette-ui-v1.templates']:
        if name == 'TDChinese.dll' and args.missing_core:
            continue
        target = plugin / (args.dll_name if name == 'TDChinesePlugin.dll' else name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.build / name, target)
    if args.invalid_profile:
        (plugin / 'compatibility/native-ui-v1.sig').write_text('invalid test profile\n', 'ascii')
    if args.script.name == 'plugin_project_boundary.py':
        # project.load starts a new process. The second fixture explicitly
        # checks auto-loading there instead of relying on a lost pending run.
        second = make_project(args.installation, root / 'second-stage', args.script)
        shutil.copyfile(second, root / 'second.toe')
    else:
        shutil.copy2(args.installation / 'Samples/Setup/Base/NewProject.toe', root / 'second.toe')
    if args.language is not None:
        (root / 'display.ini').write_text('[Display]\nChinese=' + args.language + '\n', 'ascii')
    if args.hotkey is not None:
        (root / 'hotkeys.ini').write_text('[Hotkeys]\nVersion=1\nToggleVirtualKey=' + str(args.hotkey) + '\n', 'ascii')
    stopped = threading.Event()
    observer = threading.Thread(target=observe_dialogs, args=(root, stopped, bool(args.launcher), args.dll_name), daemon=True)
    observer.start()
    try:
        result = {'plugin_boundary.py': 'plugin-boundary.json',
                  'plugin_project_boundary.py': 'plugin-project-boundary.json',
                  'plugin_passive_boundary.py': 'plugin-passive-boundary.json',
                  'plugin_failure_boundary.py': 'plugin-failure-boundary.json'}.get(args.script.name)
        if args.script.name == 'plugin_feature_boundary.py':
            import os
            result = {'shortcut_boundary': 'shortcut-boundary.json',
                      'language_switch_performance': 'language-switch-performance.json',
                      'menu_credit_boundary': 'menu-credit-boundary.json',
                      'language_control_refresh_boundary': 'language-control-refresh.json',
                      'language_state_reload': 'language-state-reload.json',
                      'user_output_boundary': 'user-output-boundary.json'}[os.environ['TDCH_TEST_PLUGIN_FEATURE']]
        if not result:
            raise ValueError('A plugin test requires an explicit completion report')
        return launch(args.installation, root, args.script, args.timeout, args.launcher, root / result,
                      wait_launcher=not args.no_launcher_wait)
    finally:
        stopped.set()
        observer.join(3)


if __name__ == '__main__':
    raise SystemExit(main())
