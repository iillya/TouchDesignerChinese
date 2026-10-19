"""Runs inside a generated, disposable project on the private test desktop."""
import ctypes
import json
import os
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
repository = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
work = out.parent
native = ctypes.CDLL(str(work / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
native.TDCH_Error.restype = ctypes.c_wchar_p
native.TDCH_SetEnabled.argtypes = [ctypes.c_int]
native.TDCH_WriteObserved.argtypes = [ctypes.c_wchar_p]
native.TDCH_CallCount.restype = ctypes.c_uint64
native.TDCH_ReplacementCount.restype = ctypes.c_uint64
result = {'slots': native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                                        str(repository / 'compatibility/native-ui-v1.sig')),
          'error': native.TDCH_Error()}
(out / 'initialize.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
if not result['slots']:
    raise RuntimeError(result['error'])
result['temporaryCopyVerified'] = bool(native.TDCH_VerifyTemporary())
test = op('/project1').create('constantCHOP', 'tdch_original_name')
test.par.value0 = 1.25
component = op('/project1').create('baseCOMP', 'tdch_user_component')
custom = component.appendCustomPage('User Page').appendStr('Usertext', label='File')[0]
custom.val = 'File Edit Save'
original = [(par.name, par.label, str(par.eval())) for par in test.pars()]
result['userText'] = custom.eval()
test.openParameters()
ui.openPreferences()


def finish():
    result['parameterDataUnchanged'] = original == [(par.name, par.label, str(par.eval())) for par in test.pars()]
    result['nodeNameUnchanged'] = test.name == 'tdch_original_name'
    result['userTextUnchanged'] = custom.eval() == 'File Edit Save' and custom.label == 'File'
    result['calls'] = native.TDCH_CallCount()
    result['replacements'] = native.TDCH_ReplacementCount()
    native.TDCH_WriteObserved(str(out / 'observed.tsv'))
    native.TDCH_SetEnabled(0)
    (out / 'display-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if all((
        result['temporaryCopyVerified'], result['parameterDataUnchanged'], result['nodeNameUnchanged'],
        result['userTextUnchanged'])) else 3)


run(finish, delayFrames=240)
