"""Read a saved display language in a fresh owned launcher process; no input."""
import ctypes as C
import json
import os
from pathlib import Path
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
saved = (out / 'display.ini').read_bytes()
expected = int(os.environ.get('TDCH_TEST_EXPECT_LANGUAGE', '0'))
assert expected in (0, 1)
kernel = C.WinDLL('kernel32')
kernel.GetModuleHandleW.argtypes = [C.c_wchar_p]
kernel.GetModuleHandleW.restype = C.c_void_p
attempts = 0


def verify():
    global attempts
    try:
        attempts += 1
        handle = kernel.GetModuleHandleW('TDChinese.dll')
        native = C.CDLL('TDChinese.dll', handle=handle) if handle else None
        if not native or not native.TDCH_ControlsReady():
            assert attempts < 100, 'Owned launcher did not become ready'
            run(verify, delayFrames=10)
            return
        module = sys.modules['_touchdesigner_chinese_menu']
        assert isinstance(module._native, C.PyDLL)
        assert native.TDCH_Language() == native.TDCH_Enabled() == expected
        assert (out / 'display.ini').read_bytes() == saved
        (out / 'language-state-reload.json').write_text(json.dumps({
            'savedLanguage': expected, 'reloadedLanguage': native.TDCH_Language(),
            'effectiveLanguage': native.TDCH_Enabled(), 'savedFileUnchanged': True,
            'sdkBindingRetainsGIL': True, 'noOSInput': True,
        }, indent=2), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 0)
    except BaseException:
        (out / 'language-reload-error.txt').write_text(traceback.format_exc(), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 2)


run(verify, delayFrames=45)
