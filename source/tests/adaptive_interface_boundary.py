"""Check derived contracts, malformed directives and the real host call sites."""
import ctypes as C
import json, os, re, sys
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
build = out.parent
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_CallCount.restype = C.c_uint64
native.TDCH_WriteCompatibilityReport.argtypes = [C.c_wchar_p]
profile = build / 'compatibility/native-ui-v1.sig'
lines = profile.read_text('ascii').splitlines()
legacy_mode = os.environ.get('TDCH_TEST_LEGACY_PROFILE') == '1'
derived_roles = [13, 27, 29, 30, 38, 48, 53, 63, 64, 65, 66, 70]
assert len(lines) == 84 and [i for i, line in enumerate(lines) if line == '@derive-v1'] == derived_roles
invalid = out / 'invalid-derived.sig'
(out / 'palette-ui-v1.templates').write_bytes((build / 'compatibility/palette-ui-v1.templates').read_bytes())
rejections = []
for index, value in [(0, '@derive-v1'), (82, '@derive-v1')] + [
        (index, value) for index in derived_roles for value in ('@derive', '@derive-v2', '@derive-v1 extra', '')]:
    altered = lines.copy()
    altered[index] = value
    invalid.write_text('\n'.join(altered) + '\n', 'ascii')
    installed = native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'), str(invalid))
    assert installed == 0 and native.TDCH_CallCount() == 0, (index, value, native.TDCH_Error())
    rejections.append({'index': index, 'directive': value, 'error': native.TDCH_Error()})
legacy = (build / 'compatibility/legacy-native-ui-v1.sig').read_text('ascii').splitlines()
for index in derived_roles:
    altered = lines.copy()
    tokens = legacy[index].split()
    tokens[0] = 'FE'
    altered[index] = ' '.join(tokens)
    invalid.write_text('\n'.join(altered) + '\n', 'ascii')
    assert native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'), str(invalid)) == 0
    assert native.TDCH_CallCount() == 0
    rejections.append({'index': index, 'badLegacyAssertionRejected': True, 'error': native.TDCH_Error()})
selected = build / 'compatibility/legacy-native-ui-v1.sig' if legacy_mode else profile
installed = native.TDCH_Initialize(str(build / 'translations/dictionary_zh.json'), str(selected))
native.TDCH_WriteCompatibilityReport(str(out / 'resolution-attempt.json'))
assert installed == 11, native.TDCH_Error()
assert native.TDCH_VerifyTemporary()
report = out / 'adaptive-interfaces.json'
assert native.TDCH_WriteCompatibilityReport(str(report))
result = json.loads(report.read_text('utf-8'))
assert result['interfaceDefinitions'] == 84 and result['machineSignatures'] == (84 if legacy_mode else 72) and result['structuralInterfaces'] == 12
# Independent file-byte reference for this tested build only. Runtime no longer
# uses these old call offsets; compare against the previous verified profile.
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from inspect_host import PE
pe = PE(Path(app.installFolder) / 'bin/libTD.dll')
def locate(index):
    pattern = b''.join(b'.' if token == '??' else re.escape(bytes([int(token, 16)])) for token in legacy[index].split())
    matches = [m.start() for m in re.finditer(pattern, pe.data, re.DOTALL)]
    assert len(matches) == 1, (index, len(matches))
    return pe.rva(matches[0])
references = {
    'toggle-off-call': (26, 0x207), 'toggle-on-call': (26, 0x302), 'ascii-to-utf8': (27, 0x305),
    'choice-render-call': (34, 0x592), 'node-string-call': (49, 0x1F7),
    'tab-shape-call': (58, 0x1BA), 'tab-glyph-width-call': (58, 0x1CE),
    'font-default-call': (63, 0x12), 'tab-font-call': (58, 0xB5),
    'font-constructor-call': (64, 0x28), 'font-family-call': (64, 0x46), 'font-face-call': (64, 0x59),
    'font-parameters-call': (70, 0x63), 'cached-label-draw-call': (72, 0xE3),
    'cached-label-measure-call': (73, 0x18), 'selector-unsubscribe-call': (75, 0x28),
    'selector-measure-call': (74, 0x18), 'parameter-label-measure-call': (77, 0x18),
    'popup-measure-call': (79, 0x18), 'default-button-measure-call': (81, 0x18),
}
for name, (index, offset) in references.items():
    assert result['resolved'][name] == locate(index) + offset, (name, result['resolved'].get(name))
assert result['resolved']['paragraph-record-slot'] == 166
assert result['resolved']['refresh-binding-member'] == 0x2258
for name, index in (('derived-ascii-draw', 27), ('derived-font-getter', 63), ('derived-font-update', 70)):
    assert result['resolved'][name] == locate(index), (name, result['resolved'][name], locate(index))
for name, index in (('derived-table-layout', 13), ('derived-choice-draw', 29), ('derived-choice-binding', 30),
                    ('derived-node-viewer-draw', 53), ('derived-default-font', 64),
                    ('derived-font-constructor', 65), ('derived-font-destructor', 66)):
    assert result['resolved'][name] == locate(index), (name, result['resolved'][name], locate(index))
assert result['resolved']['font-object-size'] == 0x168
assert result['resolved']['font-method-count'] == 5
assert result['resolved']['font-glyph-slot'] == 3
assert result['resolved']['panel-tooltip-binding-method-count'] == 2
result['legacyReferenceCallSitesMatched'] = len(references)
result['invalidDerivedDefinitionsRejected'] = rejections
(out / 'adaptive-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
