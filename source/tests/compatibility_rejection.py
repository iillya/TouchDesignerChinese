"""Unknown interfaces must fail before any display vtable is patched."""
import ctypes
import json
import os
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
resources = out.parent
assert all((resources / item).is_file() for item in (
    'translations/dictionary_zh.json', 'compatibility/native-ui-v1.sig',
    'compatibility/palette-ui-v1.templates')), 'Use the frozen native build resources'
native = ctypes.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
native.TDCH_Error.restype = ctypes.c_wchar_p
native.TDCH_CallCount.restype = ctypes.c_uint64
invalid_dictionary = out / 'invalid-dictionary.json'
dictionary_rejections = []
def envelope(entries):
    return json.dumps({'$schema': 'sp-translation-v1', 'language': 'zh-CN',
        'translations': entries}).encode('utf-8')
for name, contents in (
    ('invalid-source-utf8', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"\\udcff":"translation"}}'),
    ('invalid-target-utf8', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"original":"\\udcff"}}'),
    ('embedded-nul', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"original":"trans\\u0000lation"}}'),
    ('oversized-line', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx":"translation"}}'),
    ('oversized-entry-count', envelope({f'key{i}': 'translation' for i in range(65537)})),
    ('non-string-target', envelope({'original': ['not', 'a', 'string']})),
    ('duplicate-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"original":"first","original":"second"}}'),
    ('unknown-source-escape', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-escaped-v1:original\\\\q":"translation"}}'),
    ('unknown-target-escape', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-escaped-v1:original":"translation\\\\q"}}'),
    ('incomplete-escape', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-escaped-v1:original\\\\":"translation"}}'),
    ('decoded-empty-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-escaped-v1:":"translation"}}'),
    ('decoded-duplicate-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"original":"first","@tdch-escaped-v1:original":"second"}}'),
    ('palette-empty-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-palette-v1:":"translation"}}'),
    ('op-caption-empty-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-op-caption-v1:":"translation"}}'),
    ('op-caption-duplicate-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-op-caption-v1:Level":"first","@tdch-op-caption-v1:Level":"second"}}'),
    ('op-caption-combined-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-op-caption-v1:@tdch-factory-text-v1:Level":"translation"}}'),
    ('palette-duplicate-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-palette-v1:moviePlayer":"first","@tdch-palette-v1:moviePlayer":"second"}}'),
    ('palette-decoded-duplicate', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-palette-v1:moviePlayer":"first","@tdch-palette-v1:@tdch-escaped-v1:moviePlayer":"second"}}'),
    ('palette-unknown-escape', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-palette-v1:@tdch-escaped-v1:moviePlayer\\\\q":"translation"}}'),
    ('palette-invalid-utf8', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-palette-v1:\\udcff":"translation"}}'),
    ('palette-overlong-source', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-palette-v1:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx":"translation"}}'),
    ('node-no-prefix', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-v1:.?AVTOP_Noise@@":"translation"}}'),
    ('node-empty-prefix', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-v1:.?AVTOP_Noise@@|":"translation"}}'),
    ('node-invalid-rtti', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-v1:TOP_Noise|noise":"translation"}}'),
    ('node-invalid-prefix', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-v1:.?AVTOP_Noise@@|noise/path":"translation"}}'),
    ('node-digit-prefix', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-v1:.?AVTOP_Noise@@|1noise":"translation"}}'),
    ('factory-empty-text', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-factory-text-v1:":"translation"}}'),
    ('factory-duplicate-text', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-factory-text-v1:Volume":"first","@tdch-factory-text-v1:Volume":"second"}}'),
    ('menu-empty-key', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-menu-v1:|Root":"translation"}}'),
    ('menu-no-caption', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-menu-v1:preop|":"translation"}}'),
    ('menu-extra-separator', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-menu-v1:preop|Root|extra":"translation"}}'),
    ('menu-duplicate', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-menu-v1:preop|Root":"first","@tdch-menu-v1:preop|Root":"second"}}'),
    ('menu-combined', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-menu-v1:@tdch-builtin-label-v1:preop|Root":"translation"}}'),
    ('builtin-label-no-label', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:volume":"translation"}}'),
    ('builtin-label-empty-key', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:|Volume":"translation"}}'),
    ('builtin-label-empty-label', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:volume|":"translation"}}'),
    ('builtin-label-digit-key', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:1volume|Volume":"translation"}}'),
    ('builtin-label-invalid-key', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:volume/path|Volume":"translation"}}'),
    ('builtin-label-long-key', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv|Volume":"translation"}}'),
    ('builtin-label-extra-separator', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:volume|Volume|extra":"translation"}}'),
    ('builtin-label-duplicate', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-builtin-label-v1:volume|Volume":"first","@tdch-builtin-label-v1:volume|Volume":"second"}}'),
    ('icon-no-symbol', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-icon-v1:.?AVTOP_Noise@@":"translation"}}'),
    ('icon-empty-symbol', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-icon-v1:.?AVTOP_Noise@@|":"translation"}}'),
    ('icon-invalid-rtti', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-icon-v1:TOP_Noise|Noi":"translation"}}'),
    ('icon-invalid-symbol', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-icon-v1:.?AVTOP_Noise@@|Noi space":"translation"}}'),
    ('icon-extra-separator', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-icon-v1:.?AVTOP_Noise@@|Noi|extra":"translation"}}'),
    ('icon-duplicate-symbol', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-icon-v1:.?AVTOP_Noise@@|Noi":"first","@tdch-node-icon-v1:.?AVTOP_Noise@@|Noi":"second"}}'),
    ('node-duplicate-prefix', b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"@tdch-node-v1:.?AVTOP_Noise@@|noise":"first","@tdch-node-v1:.?AVTOP_Noise@@|noise":"second"}}'),
):
    invalid_dictionary.write_bytes(contents)
    dictionary_rejections.append({'case': name, 'rejected': native.TDCH_Initialize(
        str(invalid_dictionary), str(resources / 'compatibility/native-ui-v1.sig')) == 0,
        'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
with invalid_dictionary.open('wb') as stream:
    stream.truncate(16 * 1024 * 1024 + 1)
dictionary_rejections.append({'case': 'oversized-resource', 'rejected': native.TDCH_Initialize(
    str(invalid_dictionary), str(resources / 'compatibility/native-ui-v1.sig')) == 0,
    'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
invalid = out / 'unknown-interface.sig'
profile = (resources / 'compatibility/native-ui-v1.sig').read_text('ascii').splitlines()
valid_profile = out / 'factory-interface.sig'
valid_profile.write_text('\n'.join(profile) + '\n', 'ascii')
invalid_templates = out / 'palette-ui-v1.templates'
factory_rejections = []
for name, contents in (
    ('bad-header', 'UNKNOWN\n'),
    ('empty', 'TDCH_FACTORY_UI_V1\n'),
    ('odd-hex', 'TDCH_FACTORY_UI_V1\n1\n'),
    ('invalid-hex', 'TDCH_FACTORY_UI_V1\nzz\n'),
    ('invalid-field', 'TDCH_FACTORY_UI_V1\n' + b'1:A1'.hex() + '\n'),
    ('empty-name', 'TDCH_FACTORY_UI_V1\n' + b'0:1:A'.hex() + '\n'),
    ('embedded-zero', 'TDCH_FACTORY_UI_V1\n' + b'1:A1:\0'.hex() + '\n'),
    ('duplicate-name', 'TDCH_FACTORY_UI_V1\n' + b'1:A1:B1:A1:C'.hex() + '\n'),
    ('duplicate-schema', 'TDCH_FACTORY_UI_V1\n' + (b'1:A1:B'.hex() + '\n') * 2),
    ('oversized-field', 'TDCH_FACTORY_UI_V1\n' + (b'5000:' + b'A' * 5000 + b'1:B').hex() + '\n'),
):
    invalid_templates.write_text(contents, 'ascii')
    factory_rejections.append({'case': name, 'rejected': native.TDCH_Initialize(
        str(resources / 'translations/dictionary_zh.json'), str(valid_profile)) == 0,
        'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
invalid_templates.unlink()
factory_rejections.append({'case': 'missing', 'rejected': native.TDCH_Initialize(
    str(resources / 'translations/dictionary_zh.json'), str(valid_profile)) == 0,
    'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
invalid_templates.write_bytes((resources / 'compatibility/palette-ui-v1.templates').read_bytes())
rejections = []
for index in range(len(profile)):
    altered = profile.copy()
    tokens = altered[index].split()
    tokens[0] = 'FE' if tokens[0] != 'FE' else 'FD'
    altered[index] = ' '.join(tokens)
    invalid.write_text('\n'.join(altered) + '\n', 'ascii')
    rejections.append({'profileLine': index + 1,
        'rejected': native.TDCH_Initialize(str(resources / 'translations/dictionary_zh.json'), str(invalid)) == 0,
        'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
result = {'dictionaryRejections': dictionary_rejections, 'rejections': rejections,
    'factorySchemaRejections': factory_rejections,
    'invalidFactorySchemasRejected': all(item['rejected'] and item['noHookCalls'] for item in factory_rejections),
    'invalidDictionariesRejected': all(item['rejected'] and item['noHookCalls'] for item in dictionary_rejections),
    'unknownInterfaceRejected': all(item['rejected'] for item in rejections),
    'noHookCallsAfterRejection': all(item['noHookCalls'] for item in rejections)}
(out / 'rejection-preflight.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
assert result['invalidDictionariesRejected'], dictionary_rejections
assert result['invalidFactorySchemasRejected'], factory_rejections
record_rejections = []
record_index = 38
for name, signature in [('short-record-signature', '@derive' if profile[record_index] == '@derive-v1' else profile[record_index].split()[0]),
                        ('wildcard-record-start', '?? ' + ' '.join(profile[record_index].split()[1:]))]:
    altered = profile.copy()
    altered[record_index] = signature
    invalid.write_text('\n'.join(altered) + '\n', 'ascii')
    record_rejections.append({'case': name, 'rejected': native.TDCH_Initialize(
        str(resources / 'translations/dictionary_zh.json'), str(invalid)) == 0,
        'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
result['paragraphRecordRejections'] = record_rejections
result['invalidParagraphRecordsRejected'] = all(item['rejected'] and item['noHookCalls'] for item in record_rejections)
tooltip_rejections = []
for index in range(39, len(profile)):
    for name, signature in [('short-tooltip-signature', '@derive' if profile[index] == '@derive-v1' else profile[index].split()[0]),
                            ('wildcard-tooltip-start', '?? ' + ' '.join(profile[index].split()[1:]))]:
        altered = profile.copy()
        altered[index] = signature
        invalid.write_text('\n'.join(altered) + '\n', 'ascii')
        tooltip_rejections.append({'case': name, 'profileLine': index + 1,
            'rejected': native.TDCH_Initialize(str(resources / 'translations/dictionary_zh.json'), str(invalid)) == 0,
            'reason': native.TDCH_Error(), 'noHookCalls': native.TDCH_CallCount() == 0})
result['tooltipSignatureRejections'] = tooltip_rejections
result['invalidTooltipSignaturesRejected'] = all(item['rejected'] and item['noHookCalls'] for item in tooltip_rejections)
result['supportedInterfaceRecovered'] = native.TDCH_Initialize(
    str(resources / 'translations/dictionary_zh.json'),
    str(resources / 'compatibility/native-ui-v1.sig')) == 11
result['temporaryCopyVerified'] = bool(native.TDCH_VerifyTemporary())
(out / 'compatibility-rejection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if all(
    result[key] for key in ('invalidDictionariesRejected', 'unknownInterfaceRejected', 'noHookCallsAfterRejection',
                           'supportedInterfaceRecovered', 'temporaryCopyVerified', 'invalidParagraphRecordsRejected',
                           'invalidTooltipSignaturesRejected')) else 3)
