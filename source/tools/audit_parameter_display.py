"""Audit actual collected parameter paint, retaining every source and context.

Do not report dictionary size as UI coverage. A known but untranslated caption
is an interface gap; an unknown caption is a dictionary gap. Metadata without
paint remains unverified. Reports belong outside the source project.
"""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from audit_dictionary import ROOT, dictionary, FACTORY_TEXT_PREFIX, BUILTIN_LABEL_PREFIX, MENU_PREFIX

PAINT_SCOPES = frozenset(('parameter-label-paint', 'cached-label-paint', 'label-paint-system',
    'toggle-system', 'choice-paint-system', 'choice-paint-factory', 'choice-paint-custom',
    'cascade-paint', 'tab-paint', 'popup-paint-factory', 'popup-paint-builtin', 'popup-paint-protected'))


def expected_text(source, scopes, phase, translations):
    menu_scopes = {'choice-paint-system', 'choice-paint-factory', 'selector-getter-system',
                   'selector-getter-factory', 'popup-paint-builtin', 'popup-paint-factory',
                   'popup-getter-builtin', 'popup-getter-factory'}
    if scopes & menu_scopes:
        keys = {row['name'] for row in phase.get('parameterMenus', []) if row['display'] == source}
        if phase.get('menuParameter'):
            keys.add(phase['menuParameter'])
        targets = {translations[MENU_PREFIX + key + '|' + source] for key in keys
                   if MENU_PREFIX + key + '|' + source in translations}
        if len(targets) == 1:
            target = targets.pop()
            if scopes & {'parameter-label-paint', 'cached-label-paint'} and translations.get(source) != target:
                return None  # Two semantic contexts share one aggregated source.
            return target
        if len(targets) > 1:
            return None
    if 'builtin-label-getter' in scopes:
        targets = {translations[BUILTIN_LABEL_PREFIX + row['name'] + '|' + source]
            for row in phase.get('parameterLabels', []) if row['label'] == source
            and BUILTIN_LABEL_PREFIX + row['name'] + '|' + source in translations}
        if len(targets) == 1:
            return targets.pop()
        if len(targets) > 1:
            return None
    if scopes & {'factory-ui-getter', 'choice-paint-factory', 'selector-getter-factory',
                 'popup-paint-factory', 'popup-getter-factory'}:
        scoped = translations.get(FACTORY_TEXT_PREFIX + source)
        if scoped is not None:
            return scoped
    return translations.get(source)


def display_status(source, displays, expected, painted):
    if not painted:
        return 'getter-only'
    if expected is not None and displays - {source, expected}:
        return 'translation-mismatch'
    if len(displays) > 1:
        return 'mixed-display'
    if expected == source:
        return 'explicitly-preserved'
    if source not in displays:
        return 'translated' if expected is not None and displays == {expected} else 'unreviewed-display'
    if source in ('TOP', 'CHOP', 'SOP', 'DAT', 'MAT', 'COMP', 'POP', 'GLSL', 'GPU', 'CPU'):
        return 'preserved-technical'
    return 'interface-gaps' if expected is not None else 'dictionary-gaps'


def audit(catalogs, translations):
    terms = defaultdict(lambda: {'contexts': set(), 'displays': set(), 'scopes': set(), 'painted': False})
    metadata = defaultdict(set)
    chinese_absent = defaultdict(set)
    unvisited = []
    errors = []
    components = pages = choices = menu_skipped_components = 0
    hashes = []
    context_records = []
    width_gaps = []
    metric_phases = metric_rows = 0
    for catalog in catalogs:
        hashes.append(catalog.get('inputHashes', {}))
        if catalog.get('menuChoicesVisited') is False:
            menu_skipped_components += len(catalog['components'])
        errors.extend(catalog['errors'])
        for component in catalog['components']:
            components += 1
            for page in component['pages']:
                pages += 1
                choices += len(page['menuChoices'])
                context = component['type'] + ':' + page['page']
                for menu in page['unvisitedMenus']:
                    unvisited.append(dict(menu, context=context))
                for phase in [page] + page['menuChoices']:
                    location = context
                    if 'menuParameter' in phase:
                        location += ':' + phase['menuParameter'] + '=' + phase['menuKey']
                    for source in phase['unpaintedMetadata']:
                        metadata[source].add(location)
                    # A source seen only in English does not establish Chinese
                    # coverage. Preserve every absent phase even when another
                    # page or menu state has successfully translated it.
                    absent = phase.get('unobservedChineseMetadata',
                        set(phase.get('roles', {})) - {r['original'] for r in phase['chinese']})
                    for source in absent:
                        chinese_absent[source].add(location)
                    phase_terms = defaultdict(lambda: {'displays': set(), 'scopes': set(), 'painted': False})
                    for row in phase['chinese']:
                        if row.get('count', 0) <= 0:
                            continue
                        value = terms[row['original']]
                        value['contexts'].add(location)
                        value['displays'].add(row['display'])
                        value['scopes'].add(row['scope'])
                        value['painted'] |= row['scope'] in PAINT_SCOPES
                        item = phase_terms[(row['original'], row['scope'] in
                            ('choice-paint-custom', 'parameter-label-custom', 'parameter-label-custom-getter',
                             'popup-paint-protected', 'popup-getter-custom', 'popup-getter-unknown'))]
                        item['displays'].add(row['display'])
                        item['scopes'].add(row['scope'])
                        item['painted'] |= row['scope'] in PAINT_SCOPES
                    for (source, user_content), item in sorted(phase_terms.items()):
                        expected = expected_text(source, item['scopes'], phase, translations)
                        status = ('protected-user-content' if item['displays'] == {source} else 'user-content-changed') \
                            if user_content else display_status(source, item['displays'], expected, item['painted'])
                        if item['painted'] and source in phase.get('preservedTechnicalValues', {}):
                            status = 'preserved-technical' if item['displays'] == {source} else 'translation-mismatch'
                        context_records.append({'context': location, 'original': source,
                            'displays': sorted(item['displays']), 'scopes': sorted(item['scopes']),
                            'expectedTranslation': expected,
                            'status': status})
                    if 'displayMetrics' in phase:
                        metric_phases += 1
                    tabs = defaultdict(list)
                    for row in phase.get('displayMetrics', []):
                        if not row['original'] or row['output'] or not row['chinese']:
                            continue
                        metric_rows += 1
                        required, allocated = row['required'], row['allocated']
                        if required > allocated + .05 or (row['kind'] == 'toggle' and
                            (row['start'] < -.05 or row['start'] + required > allocated + .05)):
                            width_gaps.append(dict(row, context=location, reason='glyphs-exceed-control'))
                        if row['kind'] == 'tab':
                            tabs[row['owner']].append(row)
                    for rows in tabs.values():
                        ordered = sorted(rows, key=lambda row: row['start'])
                        for left, right in zip(ordered, ordered[1:]):
                            if left['start'] + left['allocated'] > right['start'] + .05:
                                width_gaps.append(dict(left, context=location, reason='tabs-overlap',
                                                      nextTab=right['original']))
    groups = {'translated': [], 'dictionary-gaps': [], 'interface-gaps': [], 'preserved-technical': [],
              'mixed-display': [], 'explicitly-preserved': [], 'unpainted-metadata': [],
              'unobserved-chinese-contexts': [], 'getter-only': [], 'translation-mismatch': [],
              'unreviewed-display': []}
    for source, value in sorted(terms.items()):
        row = dict(original=source, **{key: sorted(value[key]) for key in ('contexts', 'displays', 'scopes')})
        targets = {item['expectedTranslation'] for item in context_records
                   if item['original'] == source and item['expectedTranslation'] is not None}
        expected = targets.pop() if len(targets) == 1 else expected_text(source, value['scopes'], {}, translations)
        if expected:
            row['exactTranslation'] = expected
        displays = value['displays']
        technical = (source in ('TOP', 'CHOP', 'SOP', 'DAT', 'MAT', 'COMP', 'POP', 'GLSL', 'GPU', 'CPU')
                     or source == 'C' and all(context.startswith('Generators/julia.tox:Julia')
                                               for context in value['contexts']))
        group = display_status(source, displays, expected, value['painted'])
        source_contexts = [item for item in context_records if item['original'] == source]
        if source_contexts and any(item['status'] == 'preserved-technical' for item in source_contexts) and all(
            item['status'] in ('preserved-technical', 'getter-only') for item in source_contexts):
            group = 'preserved-technical'
            row['reason'] = 'Technical value preserved in every observed context, including font-family menus'
        if technical and displays == {source} and value['painted']:
            group = 'preserved-technical'
            row['reason'] = 'Operator family / graphics acronym, or the Julia fractal constant C'
        groups[group].append(row)
    for source, locations in sorted(metadata.items()):
        if source not in terms:
            groups['unpainted-metadata'].append({'original': source, 'contexts': sorted(locations)})
    for source, locations in sorted(chinese_absent.items()):
        groups['unobserved-chinese-contexts'].append({'original': source, 'contexts': sorted(locations)})
    summary = {'components': components, 'pages': pages, 'additionalMenuChoicePhases': choices,
               'distinctObservedSources': len(terms),
               'distinctPaintedSources': sum(value['painted'] for value in terms.values()),
               'groups': {key: len(rows) for key, rows in groups.items()},
               'componentsWithoutMenuTraversal': menu_skipped_components,
               'unvisitedMenus': len(unvisited), 'collectionErrors': len(errors), 'buildInputHashes': hashes,
               'observedContexts': len(context_records),
               'contextStatuses': {status: sum(row['status'] == status for row in context_records)
                   for status in sorted({row['status'] for row in context_records})},
               'phasesWithWidthEvidence': metric_phases, 'measuredControlObservations': metric_rows,
               'widthAndOverlapGaps': len(width_gaps),
               'allCatalogsFinished': all(catalog.get('finished') is True for catalog in catalogs),
               'scope': 'Collected parameter pages only. Unpainted metadata, dynamic menus and other UI '
                        'surfaces remain unverified; this is not an overall UI translation percentage.'}
    return summary, dict(groups, **{'unvisited-menus': unvisited, 'collection-errors': errors,
                                   'context-records': context_records, 'width-gaps': width_gaps})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, action='append', required=True)
    parser.add_argument('--dictionary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    destination = args.output.resolve()
    if destination == ROOT or ROOT in destination.parents:
        parser.error('Write reports outside the source project')
    translation_hash = hashlib.sha256(args.dictionary.read_bytes()).hexdigest()
    catalogs = [json.loads(path.read_text('utf-8')) for path in args.catalog]
    for path, catalog in zip(args.catalog, catalogs):
        if catalog.get('inputHashes', {}).get('translations/dictionary_zh.json') != translation_hash:
            parser.error(str(path) + ': dictionary differs from the collected frozen build')
    summary, reports = audit(catalogs, dictionary(args.dictionary))
    summary['catalogHashes'] = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in args.catalog}
    destination.mkdir(parents=True, exist_ok=True)
    for name, value in dict(reports, summary=summary).items():
        (destination / (name + '.json')).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
