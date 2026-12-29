"""A disabled plugin or a classic starter must never install a second core."""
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


def check():
    global attempts
    try:
        attempts += 1
        handle = kernel.GetModuleHandleW('TDChinesePlugin.dll')
        assert handle
        plugin = C.PyDLL('TDChinesePlugin.dll', handle=handle)
        expected = 3 if os.environ.get('TDCH_PLUGIN_DISABLED') else 2
        assert plugin.TDCH_PluginState() == expected and not plugin.TDCH_ControlsReady()
        classic = kernel.GetModuleHandleW('TDChinese.dll')
        if expected == 2:
            native = C.PyDLL('TDChinese.dll', handle=classic) if classic else None
            if not native or not native.TDCH_ControlsReady():
                assert attempts < 150
                run(check, delayFrames=10)
                return
            assert sys.modules['_touchdesigner_chinese_menu']._native._handle == classic
            native.TDCH_SetEnabled(0); assert not native.TDCH_Enabled()
            native.TDCH_SetEnabled(1); assert native.TDCH_Enabled()
        else:
            assert not classic and '_touchdesigner_chinese_menu' not in sys.modules
        (out / 'plugin-passive-boundary.json').write_text(json.dumps({
            'passed': True, 'pluginState': expected, 'noSecondDisplayCore': True,
            'classicStarterWorks': expected == 2, 'disabledCleanly': expected == 3,
            'systemInputUsed': False}, indent=2), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 0)
    except BaseException:
        (out / 'plugin-passive-error.txt').write_text(traceback.format_exc(), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 2)


run(check, delayFrames=10)
