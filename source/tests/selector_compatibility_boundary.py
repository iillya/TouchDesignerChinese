"""Reject damaged selector and refresh interfaces before installing any hook.

Existing interface/dictionary rejection coverage is recorded separately.
This fixture targets three selector methods, both UI refresh boundaries, and
valid recovery after a signature that is well formed but does not match.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
build = out.parent
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_CallCount.restype = C.c_uint64
dictionary = build / 'translations/dictionary_zh.json'
profile = build / 'compatibility/native-ui-v1.sig'
lines = profile.read_text('ascii').splitlines()
assert len(lines) == 84
invalid = out / 'invalid-selector.sig'
(out / 'palette-ui-v1.templates').write_bytes((build / 'compatibility/palette-ui-v1.templates').read_bytes())
results = []
for index in (74, 75, 76, 82, 83):
    for name, signature in (
        ('missing', ''), ('changed', '00 00 00 00'), ('short', lines[index].split()[0]),
        ('unmatched', '00 ' * 32),
        ('wildcard-start', '?? ' + ' '.join(lines[index].split()[1:]))):
        altered = lines.copy()
        altered[index] = signature
        invalid.write_text('\n'.join(altered) + '\n', 'ascii')
        installed = native.TDCH_Initialize(str(dictionary), str(invalid))
        result = {'line': index + 1, 'case': name, 'installed': installed,
                  'error': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0}
        results.append(result)
        assert installed == 0 and result['noHookCalls'], result
        (out / 'selector-compatibility-progress.json').write_text(
            json.dumps(results, ensure_ascii=False, indent=2), 'utf-8')
installed = native.TDCH_Initialize(str(dictionary), str(profile))
assert installed == 11, native.TDCH_Error()
assert native.TDCH_VerifyTemporary()
(out / 'selector-compatibility-boundary.json').write_text(json.dumps({
    'rejections': results, 'validInterfaceRecovered': True, 'temporaryCopyVerified': True,
    'inputHashes': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (profile, dictionary, build / 'TDChinese.dll')},
}, ensure_ascii=False, indent=2), 'utf-8')
C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
