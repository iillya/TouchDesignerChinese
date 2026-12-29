"""Validate the exact-text dictionary and audit collected host metadata.

The report measures metadata coverage, not painted UI coverage. Dynamic menus
and runtime-only dialogs still require separate collection and display checks.
Write reports outside the source project so collection artifacts stay temporary.
"""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
PALETTE_PREFIX = '@tdch-palette-v1:'
NODE_PREFIX = '@tdch-node-v1:'
ICON_PREFIX = '@tdch-node-icon-v1:'
FACTORY_TEXT_PREFIX = '@tdch-factory-text-v1:'
BUILTIN_LABEL_PREFIX = '@tdch-builtin-label-v1:'
OPERATOR_CAPTION_PREFIX = '@tdch-op-caption-v1:'
MENU_PREFIX = '@tdch-menu-v1:'
MAX_DICTIONARY_BYTES = 16 * 1024 * 1024
MAX_DICTIONARY_ENTRIES = 65536


def dictionary(path: Path) -> dict[str, str]:
    with path.open('rb') as stream:
        data = stream.read(MAX_DICTIONARY_BYTES + 1)
    return dictionary_bytes(data, str(path))


def dictionary_bytes(data: bytes, path: str = '<dictionary>') -> dict[str, str]:
    """Validate the exact immutable bytes that will be audited or packaged."""
    if not 0 < len(data) <= MAX_DICTIONARY_BYTES:
        raise ValueError(f'{path}: dictionary exceeds the native resource limit')
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'{path}: duplicate JSON key {key!r}')
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError(f'{path}: non-standard JSON constant {value}')

    try:
        # The runtime validates unknown numeric metadata as JSON syntax without
        # converting integers. Preserve its number type while avoiding Python's
        # integer digit limit; numeric translations still fail the string check.
        document = json.loads(data.decode('utf-8-sig'), object_pairs_hook=unique_object, parse_int=lambda _: 0,
                              parse_constant=invalid_constant)
    except RecursionError as error:
        raise ValueError(f'{path}: JSON nesting exceeds the native limit') from error
    if not isinstance(document, dict):
        raise ValueError(f'{path}: dictionary root must be an object')
    schema = document.get('$schema', document.get('schema'))
    if ('$schema' in document and 'schema' in document) or schema != 'sp-translation-v1':
        raise ValueError(f'{path}: expected sp-translation-v1 schema')
    if document.get('language') != 'zh-CN':
        raise ValueError(f'{path}: expected zh-CN language')
    def metadata(value, depth=0):
        # Native SkipValue starts each unknown root field at depth zero and
        # validates every JSON string, including metadata keys and values.
        if depth > 64:
            raise ValueError(f'{path}: JSON nesting exceeds the native limit')
        if isinstance(value, str):
            value.encode('utf-8', errors='strict')
        elif isinstance(value, dict):
            for key, child in value.items():
                key.encode('utf-8', errors='strict')
                metadata(child, depth + 1)
        elif isinstance(value, list):
            for child in value:
                metadata(child, depth + 1)

    for key, value in document.items():
        key.encode('utf-8', errors='strict')
        if key not in ('$schema', 'schema', 'language', 'translations'):
            metadata(value)
    entries = document.get('translations')
    if not isinstance(entries, dict) or not 0 < len(entries) <= MAX_DICTIONARY_ENTRIES:
        raise ValueError(f'{path}: invalid translations object or entry count')
    result = {}
    for number, (source, target) in enumerate(entries.items(), 1):
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError(f'{path}:{number}: translations must map strings to strings')
        if max(len(source.encode('utf-8')), len(target.encode('utf-8'))) > 4096:
            raise ValueError(f'{path}:{number}: text exceeds the native dictionary limit')
        scopes = (PALETTE_PREFIX, FACTORY_TEXT_PREFIX, BUILTIN_LABEL_PREFIX, NODE_PREFIX, ICON_PREFIX,
                  OPERATOR_CAPTION_PREFIX, MENU_PREFIX)
        scope = next((prefix for prefix in scopes if source.startswith(prefix)), '')
        if scope:
            source = source[len(scope):]
        if source.startswith('@tdch-'):
            raise ValueError(f'{path}:{number}: unknown or combined source scopes')
        if not source or not target or '\0' in source or '\0' in target:
            raise ValueError(f'{path}:{number}: empty or NUL-containing text')
        source = scope + source
        if scope in (BUILTIN_LABEL_PREFIX, MENU_PREFIX):
            key = source[len(scope):]
            if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,127}\|[^|]+', key):
                raise ValueError(f'{path}:{number}: invalid qualified parameter key')
        if scope == NODE_PREFIX:
            key = source[len(NODE_PREFIX):]
            if not re.fullmatch(r'\.\?AV[^|]+@@\|[A-Za-z_][A-Za-z_0-9]*', key):
                raise ValueError(f'{path}:{number}: invalid native node alias')
        if scope == ICON_PREFIX:
            key = source[len(ICON_PREFIX):]
            if not re.fullmatch(r'\.\?AV[^|]+@@\|[A-Za-z_0-9+/-]+', key):
                raise ValueError(f'{path}:{number}: invalid native node icon alias')
        result[source] = target
    return result


def audit(metadata: dict, translations: dict[str, str]):
    terms = defaultdict(Counter)
    contexts = defaultdict(set)
    helps = set()
    dynamic_menus = []
    for operator in metadata['operators']:
        for parameter in operator['parameters']:
            if parameter.get('help'):
                helps.add(parameter['help'])
            if parameter.get('hidden'):
                continue
            origin = f"{operator['type']}.{parameter['name']}"
            fields = [('label', parameter.get('label', '')), ('page', parameter.get('page', ''))]
            fields.extend(('menu', value) for value in parameter.get('menuLabels', []))
            for kind, value in fields:
                if value:
                    terms[value][kind] += 1
                    contexts[value].add(origin + ':' + kind)
            if parameter.get('menuSource'):
                dynamic_menus.append({'parameter': origin, 'source': parameter['menuSource']})
    missing = []
    covered = []
    for term, counts in terms.items():
        row = {'original': term, 'occurrences': sum(counts.values()), 'kinds': dict(counts),
               'contexts': sorted(contexts[term])}
        if term in translations:
            row['translation'] = translations[term]
            covered.append(row)
        else:
            missing.append(row)
    missing.sort(key=lambda row: (-row['occurrences'], row['original']))
    covered.sort(key=lambda row: row['original'])
    summary = {
        'dictionaryEntries': len(translations),
        'catalogOperators': metadata['catalogCount'],
        'collectedOperators': len(metadata['operators']),
        'collectionErrors': len(metadata.get('errors', [])),
        'distinctDisplayMetadataTerms': len(terms),
        'translatedMetadataTerms': len(covered),
        'untranslatedMetadataTerms': len(missing),
        'distinctHelpTexts': len(helps),
        'translatedHelpTexts': len(helps.intersection(translations)),
        'uncollectedDynamicMenus': len(dynamic_menus),
        'scope': 'Exact label/page/static-menu metadata only; not UI render coverage. '
                 'Untranslated terms include technical names that may need to retain their original spelling.',
    }
    return summary, missing, covered, dynamic_menus


def audit_helps(metadata: dict, translations: dict[str, str]):
    """List every help source and its parameters, including hidden metadata.

    Keeping all contexts lets later native checks distinguish untranslated text
    from help that the host does not expose through a particular widget.
    """
    contexts = defaultdict(list)
    for operator in metadata['operators']:
        for parameter in operator['parameters']:
            source = parameter.get('help')
            if source:
                contexts[source].append({
                    'operator': operator['type'], 'family': operator['family'],
                    'parameter': parameter['name'], 'label': parameter.get('label', ''),
                    'page': parameter.get('page', ''), 'style': parameter.get('style', ''),
                    'hidden': bool(parameter.get('hidden')),
                })
    missing, covered = [], []
    for source, uses in contexts.items():
        row = {'original': source, 'occurrences': len(uses), 'contexts': uses}
        if source in translations:
            row['translation'] = translations[source]
            covered.append(row)
        else:
            missing.append(row)
    missing.sort(key=lambda row: (-row['occurrences'], row['original']))
    covered.sort(key=lambda row: row['original'])
    return missing, covered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path, default=ROOT / 'translations/dictionary_zh.json')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT or ROOT in output.parents:
        parser.error('Write audit reports outside the source project')
    translations = dictionary(args.dictionary)
    metadata = json.loads(args.metadata.read_text('utf-8'))
    summary, missing, covered, dynamic = audit(metadata, translations)
    help_missing, help_covered = audit_helps(metadata, translations)
    assert len(help_missing) + len(help_covered) == summary['distinctHelpTexts']
    assert len(help_covered) == summary['translatedHelpTexts']
    summary['untranslatedHelpTexts'] = len(help_missing)
    summary['inputHashes'] = {name: hashlib.sha256(path.read_bytes()).hexdigest()
                            for name, path in [('metadata', args.metadata), ('dictionary', args.dictionary)]}
    output.mkdir(parents=True, exist_ok=True)
    for name, value in [('summary', summary), ('missing', missing), ('covered', covered),
                        ('dynamic-menus', dynamic), ('help-missing', help_missing),
                        ('help-covered', help_covered)]:
        (output / (name + '.json')).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    with (output / 'missing.tsv').open('w', encoding='utf-8', newline='\n') as stream:
        stream.write('occurrences\toriginal_as_json\tcontexts\n')
        for row in missing:
            stream.write(f"{row['occurrences']}\t{json.dumps(row['original'], ensure_ascii=False)}\t"
                         + ', '.join(row['contexts']) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
