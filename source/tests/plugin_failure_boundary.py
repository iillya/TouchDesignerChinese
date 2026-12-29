"""An invalid shared profile must leave original UI and input available."""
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
baseline = [(n.path, n.type) for n in op('/project1').children]
attempts = 0


def verify():
    global attempts
    try:
        attempts += 1
        handle = kernel.GetModuleHandleW('TDChinesePlugin.dll')
        assert handle
        adapter = C.PyDLL('TDChinesePlugin.dll', handle=handle)
        adapter.TDCH_PluginError.restype = C.c_wchar_p
        state = adapter.TDCH_PluginState()
        if state == 0:
            assert attempts < 100
            run(verify, delayFrames=10)
            return
        assert state == -1 and adapter.TDCH_PluginError()
        core = kernel.GetModuleHandleW('TDChinese.dll')
        if core:
            native = C.PyDLL('TDChinese.dll', handle=core)
            assert not native.TDCH_Enabled() and not native.TDCH_ControlsReady()
            native.TDCH_CallCount.restype = C.c_uint64
            assert native.TDCH_CallCount() == 0
        assert [(n.path, n.type) for n in op('/project1').children] == baseline
        assert not op('/ui/dialogs/mainmenu/tdch_menu_links')
        (out / 'plugin-failure-boundary.json').write_text(json.dumps({
            'passed': True, 'failedClosed': True, 'error': adapter.TDCH_PluginError(),
            'noNativeDisplayCalls': True, 'noMenuOrProjectEdits': True,
            'systemInputUsed': False}, ensure_ascii=False, indent=2), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 0)
    except BaseException:
        (out / 'plugin-failure-error.txt').write_text(traceback.format_exc(), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 2)


run(verify, delayFrames=20)
