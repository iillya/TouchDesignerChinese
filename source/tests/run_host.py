"""Run a generated TouchDesigner test project on a separate Windows desktop.

Never attaches to an existing process. Generated projects, output and native
build products belong in the caller's temporary test directory.
"""
from __future__ import annotations

import argparse
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid


class STARTUPINFO(C.Structure):
    _fields_ = [('cb', W.DWORD), ('lpReserved', W.LPWSTR), ('lpDesktop', W.LPWSTR),
                ('lpTitle', W.LPWSTR), ('dwX', W.DWORD), ('dwY', W.DWORD),
                ('dwXSize', W.DWORD), ('dwYSize', W.DWORD),
                ('dwXCountChars', W.DWORD), ('dwYCountChars', W.DWORD),
                ('dwFillAttribute', W.DWORD), ('dwFlags', W.DWORD),
                ('wShowWindow', W.WORD), ('cbReserved2', W.WORD),
                ('lpReserved2', C.POINTER(C.c_byte)), ('hStdInput', W.HANDLE),
                ('hStdOutput', W.HANDLE), ('hStdError', W.HANDLE)]


class PROCESS_INFORMATION(C.Structure):
    _fields_ = [('hProcess', W.HANDLE), ('hThread', W.HANDLE),
                ('dwProcessId', W.DWORD), ('dwThreadId', W.DWORD)]


class JOB_BASIC_LIMITS(C.Structure):
    _fields_ = [('processTime', C.c_int64), ('jobTime', C.c_int64), ('flags', W.DWORD),
                ('minimum', C.c_size_t), ('maximum', C.c_size_t), ('processLimit', W.DWORD),
                ('affinity', C.c_size_t), ('priority', W.DWORD), ('scheduling', W.DWORD)]


class JOB_LIMITS(C.Structure):
    _fields_ = [('basic', JOB_BASIC_LIMITS), ('io', C.c_uint64 * 6), ('memory', C.c_size_t * 4)]


class JOB_ACCOUNTING(C.Structure):
    _fields_ = [('times', C.c_int64 * 4), ('faults', W.DWORD), ('total', W.DWORD),
                ('active', W.DWORD), ('terminated', W.DWORD)]


def make_project(installation: Path, root: Path, script: Path) -> Path:
    root = root.resolve()
    # Frozen runners live beside external reports. Locate the actual source
    # boundary from the destination, rather than the runner's relocated path.
    if any((directory / 'source/tests/run_host.py').is_file()
           and (directory / 'source/native/display_hook.cpp').is_file()
           for directory in (root, *root.parents)):
        raise ValueError('Generated projects must stay outside the source repository')
    if not script.is_file():
        raise ValueError('Test script does not exist')
    root.mkdir(parents=True, exist_ok=True)
    project = root / 'tdch_test.toe'
    if project.exists() or project.with_suffix('.toe.dir').exists():
        raise ValueError('Use a fresh test directory; existing projects are never overwritten')
    shutil.copy2(installation / 'Samples/Setup/Base/NewProject.toe', project)
    expansion = subprocess.run([str(installation / 'bin/toeexpand.exe'), project.as_posix()],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    expanded = project.with_suffix('.toe.dir')
    # toeexpand reports one expanded project as exit code 1. Also require its
    # actual outputs, so that convention never accepts a partial expansion.
    if expansion.returncode not in (0, 1) or not (expanded / 'project1.n').is_file() or not project.with_suffix('.toe.toc').is_file():
        raise RuntimeError(expansion.stdout.decode(errors='replace'))
    component = expanded / 'project1'
    component.mkdir()
    (component / 'tdch_bootstrap.n').write_text(
        'DAT:execute\ntile 0 0 130 90\nflags = viewer 1 parlanguage 0\n'
        'color 0.55 0.55 0.55\nview -1 8 0 1 1 1 0 -5.89823 0 0 1 1 0\nend\n', encoding='utf-8')
    payload = ('def onStart():\n'
               '    import os, pathlib, traceback, sys\n'
               '    sys.dont_write_bytecode = True\n'
               '    root = os.environ.get("TDCH_TEST_ROOT")\n'
               '    if root:\n'
               '        pathlib.Path(root, "bootstrap-start.txt").write_text(str(project.folder), "utf-8")\n'
               '    if not root or pathlib.Path(project.folder).resolve() != pathlib.Path(root).resolve():\n'
               '        return\n'
               '    try:\n'
               '        filename = os.environ["TDCH_TEST_SCRIPT"]\n'
               '        exec(compile(pathlib.Path(filename).read_text("utf-8"), filename, "exec"), globals())\n'
               '    except BaseException:\n'
               '        pathlib.Path(root, "bootstrap-error.txt").write_text(traceback.format_exc(), "utf-8")\n'
               '        import ctypes\n'
               '        ctypes.WinDLL("kernel32").TerminateProcess(ctypes.c_void_p(-1), 2)\n').encode('utf-8')
    callback_file = root / 'tdch_bootstrap.py'
    callback_file.write_bytes(payload)
    # Let the host read a plain UTF-8 callback file through its supported DAT
    # parameters instead of fabricating version-dependent binary DAT cells.
    (component / 'tdch_bootstrap.parm').write_text(
        '?\nfromop 0 ..\nstart 0 on\ncreate 0 off\nframeend 0 off\nframestart 0 off\n'
        f'file 0 "{callback_file.as_posix()}"\nsyncfile 0 on\nloadonstart 0 on\n'
        'defaultreadencoding 0 utf-8\n?\n', encoding='utf-8')
    toc = project.with_suffix('.toe.toc')
    with toc.open('a', encoding='utf-8', newline='\n') as stream:
        for suffix in ('n', 'parm'):
            stream.write(f'project1/tdch_bootstrap.{suffix}\n')
    collapse = subprocess.run([str(installation / 'bin/toecollapse.exe'), project.as_posix()],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if collapse.returncode or project.stat().st_size <= 770:
        raise RuntimeError(collapse.stdout.decode(errors='replace'))
    return project


def launch(installation: Path, root: Path, script: Path, timeout: int, launcher: Path | None = None,
           required_result: Path | None = None, wait_launcher: bool = True, launcher_uses_settings: bool = False,
           project_name: str | None = None):
    if not 1 <= timeout <= 86400:
        raise ValueError('Owned test timeout must be between 1 and 86400 seconds')
    if required_result is not None:
        if (root.resolve() not in required_result.resolve().parents or required_result.exists() or
                required_result.is_symlink()):
            raise ValueError('Completion report must be a new file inside this fixture')
    project = make_project(installation, root, script)
    if project_name is not None:
        name = Path(project_name)
        if name.name != project_name or name.suffix.lower() != '.toe':
            raise ValueError('The test project name must be a .toe basename')
        project = project.rename(project.with_name(project_name))
    kernel = C.WinDLL('kernel32', use_last_error=True)
    user = C.WinDLL('user32', use_last_error=True)
    user.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]
    user.CreateDesktopW.restype = W.HANDLE
    user.CloseDesktop.argtypes = [W.HANDLE]
    kernel.CreateProcessW.argtypes = [W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p,
                                      W.BOOL, W.DWORD, C.c_void_p, W.LPCWSTR,
                                      C.POINTER(STARTUPINFO), C.POINTER(PROCESS_INFORMATION)]
    kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    kernel.GetExitCodeProcess.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
    kernel.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    kernel.CreateJobObjectW.argtypes = [C.c_void_p, W.LPCWSTR]
    kernel.CreateJobObjectW.restype = W.HANDLE
    kernel.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
    kernel.QueryInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p]
    kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    kernel.ResumeThread.argtypes = [W.HANDLE]
    kernel.ResumeThread.restype = W.DWORD
    desktop_name = 'TDChineseTest_' + uuid.uuid4().hex
    desktop = user.CreateDesktopW(desktop_name, None, None, 0, 0x01ff, None)
    if not desktop:
        raise C.WinError(C.get_last_error())
    info = STARTUPINFO(cb=C.sizeof(STARTUPINFO), lpDesktop='WinSta0\\' + desktop_name)
    process = PROCESS_INFORMATION()
    environment = dict(os.environ, TDCH_TEST_ROOT=str(root.resolve()),
                       TDCH_TEST_SCRIPT=str(script.resolve()), TOUCH_NO_UPDATE_CHECK='1',
                       TOUCH_QUICK_CRASH='1', PYTHONDONTWRITEBYTECODE='1')
    block = C.create_unicode_buffer('\0'.join(f'{key}={value}' for key, value in
                                            sorted(environment.items(), key=lambda item:item[0].upper())) + '\0\0')
    executable = installation / 'bin/TouchDesigner.exe'
    arguments = [str(executable), str(project)]
    if launcher:
        arguments = [str(launcher), '--report', str(root / 'launcher.json')]
        if not launcher_uses_settings:
            arguments += ['--host', str(executable)]
        if wait_launcher:
            arguments.append('--wait')
        arguments += ['--', str(project)]
        executable = launcher
    command = C.create_unicode_buffer(subprocess.list2cmdline(arguments))
    started = False
    job = kernel.CreateJobObjectW(None, None)
    limits = JOB_LIMITS()
    limits.basic.flags = 0x2000  # KILL_ON_JOB_CLOSE; successors inherit membership.
    try:
        if not job or not kernel.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits)):
            raise C.WinError(C.get_last_error())
        if not kernel.CreateProcessW(str(executable), command, None, None, False, 0x404,
                                     block, str(root), C.byref(info), C.byref(process)):
            raise C.WinError(C.get_last_error())
        started = True
        if not kernel.AssignProcessToJobObject(job, process.hProcess) or kernel.ResumeThread(process.hThread) == 0xffffffff:
            kernel.TerminateProcess(process.hProcess, 125)
            kernel.WaitForSingleObject(process.hProcess, 5000)
            raise RuntimeError('Owned host could not enter its lifetime job')
        (root / 'process.json').write_text(json.dumps(dict(pid=process.dwProcessId,
            desktop=desktop_name, project=str(project), started=time.time(), lifetimeJob=True), indent=2), 'utf-8')
        print(f'Independent test PID {process.dwProcessId}, private desktop {desktop_name}', flush=True)
        deadline = time.monotonic() + timeout
        outcome = kernel.WaitForSingleObject(process.hProcess, timeout * 1000)
        if outcome == 0x102:
            kernel.TerminateProcess(process.hProcess, 124)
            kernel.WaitForSingleObject(process.hProcess, 5000)
            raise TimeoutError('Only the newly created test process was terminated after timeout')
        if outcome != 0:
            error = C.get_last_error()
            kernel.TerminateProcess(process.hProcess, 125)
            kernel.WaitForSingleObject(process.hProcess, 5000)
            raise C.WinError(error)
        code = W.DWORD()
        if not kernel.GetExitCodeProcess(process.hProcess, C.byref(code)):
            raise C.WinError(C.get_last_error())
        if code.value == 0 and required_result is not None:
            while True:
                accounting = JOB_ACCOUNTING()
                if not kernel.QueryInformationJobObject(job, 1, C.byref(accounting), C.sizeof(accounting), None):
                    raise C.WinError(C.get_last_error())
                if not accounting.active:
                    if not required_result.is_file():
                        raise RuntimeError('Host exited without required completion report: ' + str(required_result))
                    completed = json.loads(required_result.read_text('utf-8'))
                    if isinstance(completed, dict) and completed.get('passed', True) is not True:
                        raise RuntimeError('Completion report did not pass')
                    (root / 'job-completion.json').write_text(json.dumps({
                        'initialProcessId': process.dwProcessId, 'totalProcesses': accounting.total,
                        'activeProcesses': accounting.active, 'terminatedProcesses': accounting.terminated,
                        'requiredResult': required_result.name}, indent=2), 'utf-8')
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError('Owned successor did not complete; lifetime job will close it')
                time.sleep(.1)
        print(f'Test exit code: {code.value}', flush=True)
        return code.value
    finally:
        if job:
            kernel.CloseHandle(job)  # Includes project.load successors, never user processes.
        if started:
            # Exceptions while writing receipts or waiting must not orphan the
            # process this runner owns. Never discover/terminate by reused PID.
            if kernel.WaitForSingleObject(process.hProcess, 0) == 0x102:
                kernel.TerminateProcess(process.hProcess, 125)
                kernel.WaitForSingleObject(process.hProcess, 5000)
            kernel.CloseHandle(process.hThread)
            kernel.CloseHandle(process.hProcess)
        user.CloseDesktop(desktop)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installation', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--script', type=Path, required=True)
    parser.add_argument('--timeout', type=int, default=90)
    parser.add_argument('--launcher', type=Path)
    arguments = parser.parse_args()
    raise SystemExit(launch(arguments.installation, arguments.root.resolve(),
                            arguments.script, arguments.timeout, arguments.launcher))
