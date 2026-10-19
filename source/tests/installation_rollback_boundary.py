"""Inject installation failures in our disposable host and verify exact rollback."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import sys
import time

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from inspect_host import PE

build = out.parent
k = C.WinDLL('kernel32')
k.GetModuleHandleW.argtypes = [C.c_wchar_p]
k.GetModuleHandleW.restype = C.c_void_p
k.ReadProcessMemory.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_size_t, C.c_void_p]
base = k.GetModuleHandleW('libTD.dll')
pe = PE(Path(app.installFolder) / 'bin/libTD.dll')
sections = [s for s in pe.sections if s['name'] in ('.text', '.rdata')]


def fingerprints():
    result = {}
    for section in sections:
        value = C.create_string_buffer(section['virtual_size'])
        assert k.ReadProcessMemory(C.c_void_p(-1), base + section['rva'], value, len(value), None)
        result[section['name']] = hashlib.sha256(value.raw).hexdigest()
    return result


before = fingerprints()
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_CallCount.restype = C.c_uint64
dictionary = str(build / 'translations/dictionary_zh.json')
profile = str(build / 'compatibility/native-ui-v1.sig')
cases = []
for stage in (1, 20, 52, 60, 64, 67, 70, 71, 72, 73, 74, 75, 76, 77):
    os.environ['TDCH_TEST_FAIL_INSTALL_AFTER'] = str(stage)
    start = time.perf_counter()
    count = native.TDCH_Initialize(dictionary, profile)
    error = native.TDCH_Error()
    result = {'stage': stage, 'installed': count, 'error': error,
              'codeAndVtablesRestoredExactly': fingerprints() == before,
              'noHookCalls': native.TDCH_CallCount() == 0,
              'seconds': time.perf_counter() - start}
    cases.append(result)
    (out / 'installation-rollback-progress.json').write_text(json.dumps(cases, indent=2), 'utf-8')
    assert count == 0 and error == 'Diagnostic installation fault', result
    assert result['codeAndVtablesRestoredExactly'] and result['noHookCalls'], result
os.environ.pop('TDCH_TEST_FAIL_INSTALL_AFTER')
start = time.perf_counter()
assert native.TDCH_Initialize(dictionary, profile) == 11, native.TDCH_Error()
seconds = time.perf_counter() - start
assert native.TDCH_Initialize(dictionary, profile) == 11
assert native.TDCH_VerifyTemporary()
(out / 'installation-rollback-boundary.json').write_text(json.dumps({
    'cases': cases, 'validInstallationRecovered': True, 'initializationIdempotent': True,
    'temporaryCopyVerified': True, 'validInitializationSeconds': seconds,
    'inputHashes': {p.relative_to(build).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (build / 'TDChinese.dll', build / 'translations/dictionary_zh.json',
                             build / 'compatibility/native-ui-v1.sig', build / 'compatibility/palette-ui-v1.templates')},
}, indent=2), 'utf-8')
k.TerminateProcess(C.c_void_p(-1), 0)
