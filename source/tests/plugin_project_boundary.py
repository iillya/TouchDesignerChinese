"""Load a second clean project while the global plugin and menu keep working."""
import ctypes as C
import json
import os
from pathlib import Path
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
kernel = C.WinDLL('kernel32')
kernel.GetModuleHandleW.argtypes = [C.c_wchar_p]
kernel.GetModuleHandleW.restype = C.c_void_p
attempts = 0
native = None
before_handle = None


def guarded(callback, frames=10):
    def action():
        try:
            callback()
        except BaseException:
            (out / 'project-switch-error.txt').write_text(traceback.format_exc(), 'utf-8')
            kernel.TerminateProcess(C.c_void_p(-1), 2)
    run(action, delayFrames=frames, delayRef=op.TDResources)


def after():
    global native
    assert Path(project.name).stem == 'second', project.name
    handle = kernel.GetModuleHandleW('TDChinese.dll')
    assert handle
    native = C.PyDLL('TDChinese.dll', handle=handle)
    if not native.TDCH_ControlsReady():
        guarded(after)
        return
    native.TDCH_VerifyDisplayCopy.argtypes = [C.c_char_p, C.c_char_p]
    requested = json.loads((out / 'project-switch-request.json').read_text('utf-8'))
    assert requested['pid'] != os.getpid(), 'This host uses process replacement for project.load'
    module = sys.modules['_touchdesigner_chinese_menu']
    assert module.verify_layout() and module._native._handle == handle
    assert not any('tdchinese' in n.type.lower() for n in op('/project1').findChildren())
    native.TDCH_SetEnabled(0)
    assert not native.TDCH_Enabled()
    native.TDCH_SetEnabled(1)
    assert native.TDCH_Enabled()
    assert native.TDCH_VerifyDisplayCopy(b'File', '文件'.encode())
    (out / 'plugin-project-boundary.json').write_text(json.dumps({
        'passed': True, 'newProject': project.name, 'pluginAutomaticallyReloaded': True,
        'originalProcessId': requested['pid'], 'newProcessId': os.getpid(),
        'noPluginNodeRequired': True, 'menuSurvives': True, 'switchAfterProjectLoad': True,
        'displayAndOutputGuard': True, 'systemInputUsed': False}, indent=2), 'utf-8')
    kernel.TerminateProcess(C.c_void_p(-1), 0)


def initialize():
    global attempts, native, before_handle
    attempts += 1
    before_handle = kernel.GetModuleHandleW('TDChinese.dll')
    assert before_handle
    native = C.PyDLL('TDChinese.dll', handle=before_handle)
    provider = 'plugin'
    if native.TDCH_PluginState() == -2:
        classic = kernel.GetModuleHandleW('TDChinese.dll')
        native = C.PyDLL('TDChinese.dll', handle=classic) if classic else None
        provider = 'classic'
    if not native or not native.TDCH_ControlsReady():
        assert attempts < 100
        guarded(initialize)
        return
    native.TDCH_VerifyDisplayCopy.argtypes = [C.c_char_p, C.c_char_p]
    assert (out / 'second.toe').is_file()
    (out / 'project-switch-request.json').write_text(json.dumps({
        'pid': os.getpid(), 'provider': provider, 'nativeHandle': before_handle, 'loadDoc': project.load.__doc__}), 'utf-8')
    project.load((out / 'second.toe').as_posix())


guarded(after if Path(project.name).stem == 'second' else initialize, 1)
