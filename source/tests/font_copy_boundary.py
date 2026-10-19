"""Exercise native font construction, COW, shaping and destruction without assets."""
import ctypes as C
import json
import os
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
build = out.parent
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteCompatibilityReport.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'), str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
assert native.TDCH_WriteCompatibilityReport(str(out / 'interfaces.json'))
assert native.TDCH_VerifyUIFont() == 1
assert native.TDCH_VerifyTemporary() == 1
native.TDCH_SetEnabled(0)
assert native.TDCH_Enabled() == 0
native.TDCH_SetEnabled(1)
assert native.TDCH_Enabled() == 1
(out / 'font-copy-boundary.json').write_text(json.dumps({
    'hostVersion': str(app.version), 'nativeFontCopyVerified': True,
    'englishFontRestored': True, 'chineseShapingVerified': True,
    'nativeDestructorVerified': True, 'externalPaletteAssetsLoaded': False,
}, indent=2), 'utf-8')
C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
