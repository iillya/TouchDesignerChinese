"""Install/run/uninstall the test-mode package only in a fresh TEMP fixture."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import winreg

sys.dont_write_bytecode = True
from run_host import STARTUPINFO, PROCESS_INFORMATION, JOB_LIMITS, JOB_ACCOUNTING, launch


def private_process(executable, arguments):
    kernel = C.WinDLL('kernel32', use_last_error=True)
    user = C.WinDLL('user32', use_last_error=True)
    user.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]
    user.CreateDesktopW.restype = W.HANDLE
    user.CloseDesktop.argtypes = [W.HANDLE]
    kernel.CreateProcessW.argtypes = [W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p, W.BOOL, W.DWORD,
        C.c_void_p, W.LPCWSTR, C.POINTER(STARTUPINFO), C.POINTER(PROCESS_INFORMATION)]
    kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    kernel.GetExitCodeProcess.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
    kernel.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    kernel.CreateJobObjectW.argtypes = [C.c_void_p, W.LPCWSTR]
    kernel.CreateJobObjectW.restype = W.HANDLE
    kernel.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    kernel.QueryInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p]
    kernel.ResumeThread.argtypes = [W.HANDLE]
    kernel.ResumeThread.restype = W.DWORD
    name = 'TDChineseTest_Setup_' + uuid.uuid4().hex
    desktop = user.CreateDesktopW(name, None, None, 0, 0x1ff, None)
    if not desktop:
        raise C.WinError(C.get_last_error())
    startup = STARTUPINFO(cb=C.sizeof(STARTUPINFO), lpDesktop='WinSta0\\' + name)
    process = PROCESS_INFORMATION()
    command = C.create_unicode_buffer(subprocess.list2cmdline([str(executable), *arguments]))
    started = False
    job = kernel.CreateJobObjectW(None, None)
    try:
        limits = JOB_LIMITS()
        limits.basic.flags = 0x2000  # KILL_ON_JOB_CLOSE, owned descendants only.
        if not job or not kernel.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits)):
            raise C.WinError(C.get_last_error())
        if not kernel.CreateProcessW(str(executable), command, None, None, False, 4, None,
                                     str(executable.parent), C.byref(startup), C.byref(process)):
            raise C.WinError(C.get_last_error())
        started = True
        if (not kernel.AssignProcessToJobObject(job, process.hProcess) or
                kernel.ResumeThread(process.hThread) == 0xffffffff):
            raise C.WinError(C.get_last_error())
        deadline = time.monotonic() + 60
        outcome = kernel.WaitForSingleObject(process.hProcess, 60000)
        if outcome == 0x102:
            kernel.TerminateProcess(process.hProcess, 124)
            raise TimeoutError('Only this owned installer test process tree was terminated')
        if outcome != 0:
            raise C.WinError(C.get_last_error())
        code = W.DWORD()
        if not kernel.GetExitCodeProcess(process.hProcess, C.byref(code)):
            raise C.WinError(C.get_last_error())
        # Inno's uninstaller can finish in a temporary child after the original
        # EXE exits. Returning earlier races the next setup with final cleanup.
        while True:
            accounting = JOB_ACCOUNTING()
            if not kernel.QueryInformationJobObject(job, 1, C.byref(accounting), C.sizeof(accounting), None):
                raise C.WinError(C.get_last_error())
            if not accounting.active:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError('Owned installer descendants did not finish')
            time.sleep(.05)
        return code.value
    finally:
        if job:
            kernel.CloseHandle(job)
        if started:
            if kernel.WaitForSingleObject(process.hProcess, 0) == 0x102:
                kernel.TerminateProcess(process.hProcess, 125)
                kernel.WaitForSingleObject(process.hProcess, 5000)
            kernel.CloseHandle(process.hThread)
            kernel.CloseHandle(process.hProcess)
        user.CloseDesktop(desktop)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installer', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--installation', type=Path, required=True)
    args = parser.parse_args()
    info = json.loads(args.installer.with_name('package-build.json').read_text('utf-8'))
    if info.get('isolatedTest') is not True or digest(args.installer) != info['sha256']:
        raise ValueError('Use the verified test-mode installer only')
    root = args.root.resolve()
    if not root.is_relative_to(Path(tempfile.gettempdir()).resolve()) or root.exists():
        raise ValueError('Use a fresh fixture strictly under system TEMP')
    classes = r'Software\TouchDesignerChinese\InstallerTests\Classes'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, classes) as existing:
            if winreg.QueryInfoKey(existing)[:2] != (0, 0):
                raise ValueError('Private test association already exists')
    except FileNotFoundError:
        pass
    host = root / 'host'
    binary = host / 'bin'
    binary.mkdir(parents=True)
    for name in ('TouchDesigner.exe', 'libTD.dll'):
        shutil.copy2(args.installation / 'bin' / name, binary / name)
    before = {name: digest(binary / name) for name in ('TouchDesigner.exe', 'libTD.dll')}
    result = {'installExit': private_process(args.installer, ['/VERYSILENT', '/SUPPRESSMSGBOXES',
        '/NORESTART', '/DIR=' + str(host), '/TASKS=fileassoc', '/LOG=' + str(root / 'install.log')])}
    payload = host / 'ChineseLauncher'
    manifest = json.loads((payload / 'manifest.json').read_text('utf-8'))
    result['payloadHashesMatch'] = all(digest(payload / entry['name']) == entry['sha256'] for entry in manifest['files'])
    result['hostUnchangedAfterInstall'] = before == {name: digest(binary / name) for name in before}
    sentinel = payload / 'user-added.txt'
    sentinel.write_text('Preserve this user file.', 'utf-8')
    try:
        launcher = payload / 'TDChineseLauncher.exe'
        key = classes + r'\TouchDesignerChinese.Project\shell\open\command'
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as association:
            result['associationCommandMatches'] = winreg.QueryValue(association, None) == f'"{launcher}" -- "%1"'
        # Keep all installed payloads and the association private. Only the
        # fixture's settings point at the complete real host used for rendering.
        (payload / 'settings.ini').write_text(f'[Host]\nExecutable={args.installation / "bin/TouchDesigner.exe"}\n', 'utf-8')
        session = root / 'project with spaces'
        result['installedLauncherExit'] = launch(args.installation, session,
            Path(__file__).with_name('launcher_boundary.py'), 90, launcher,
            required_result=session / 'launcher-boundary.json', wait_launcher=False,
            launcher_uses_settings=True, project_name='双击 工程.toe')
    except Exception as error:
        result['installedLauncherExit'] = -1
        result['hostTestError'] = str(error)
    result['uninstallExit'] = private_process(payload / '.inno/unins000.exe',
        ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/LOG=' + str(root / 'uninstall.log')])
    result['hostUnchangedAfterUninstall'] = before == {name: digest(binary / name) for name in before}
    result['userFilePreserved'] = sentinel.read_text('utf-8') == 'Preserve this user file.'
    result['ownedPayloadRemoved'] = all(not (payload / entry['name']).exists() for entry in manifest['files'])
    (root / 'installer-boundary.json').write_text(json.dumps(result, indent=2), 'utf-8')
    print(json.dumps(result, indent=2))
    if any(result[key] != 0 for key in ('installExit', 'installedLauncherExit', 'uninstallExit')) or not all(
        result.get(key) for key in ('associationCommandMatches', 'payloadHashesMatch', 'hostUnchangedAfterInstall', 'hostUnchangedAfterUninstall',
                               'userFilePreserved', 'ownedPayloadRemoved')):
        raise SystemExit(3)


if __name__ == '__main__':
    main()
