"""Verify native tab width, reflow and toggle glyph bounds in an owned host.

Reuse the factory page fixture's model, English restoration and output-pixel
checks. Do not reopen the window or request SDK refresh after changing language:
this also verifies that the native language toggle invalidates cached windows.
Inspect actual native layout records, not dictionary presence alone.
"""
import os
from pathlib import Path

fixture = Path(os.environ['TDCH_TEST_SCRIPT']).with_name('factory_palette_boundary.py')
source = fixture.read_text('utf-8')
assert source.endswith('later(initialize, 45)\n')
exec(compile(source.rsplit('later(initialize, 45)', 1)[0], str(fixture), 'exec'), globals())
native.TDCH_WriteDisplayMetrics.argtypes = [C.c_wchar_p]
original_records = records
metric_phases = []


def records(name):
    rows = original_records(name)
    path = out / ('metrics-' + str(index) + '-' + name + '.jsonl')
    assert native.TDCH_WriteDisplayMetrics(str(path))
    metrics = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    metric_phases.append({'page': pages[index], 'phase': name, 'rows': metrics})
    if name == 'restored' and index == len(pages) - 1:
        verify_metrics()
    return rows


def groups(rows):
    grouped = {}
    for row in rows:
        if row['kind'] == 'tab':
            grouped.setdefault(row['owner'], {})[row['original']] = row
    return [group for group in grouped.values() if set(pages) <= set(group)]


def verify_metrics():
    refreshes = [row for row in original_records('refresh-final')
                 if row['scope'] == 'ui-refresh' and row['display'] == 'synchronous']
    assert sum(row['count'] for row in refreshes) >= len(pages) * 2, refreshes
    widths = []
    toggles = []
    for page in pages:
        phases = {row['phase']: row['rows'] for row in metric_phases if row['page'] == page}
        english = groups(phases['english'])
        chinese = groups(phases['chinese'])
        restored = groups(phases['restored'])
        assert english and chinese and restored, (page, phases)
        left, middle, right = english[0], chinese[0], restored[0]
        for name in pages:
            a, b, c = left[name], middle[name], right[name]
            assert a['display'] == c['display'] == name, (page, name, a, c)
            assert b['display'] == translations.get(name, name), (page, name, b)
            assert abs(a['required'] - c['required']) < 0.01, (page, name, a, c)
            # The fixture's default parameter window fits its eight page tabs.
            assert b['allocated'] + 0.05 >= b['required'], (page, name, b)
        ordered = sorted(middle.values(), key=lambda row: row['start'])
        for a, b in zip(ordered, ordered[1:]):
            assert a['start'] + a['allocated'] <= b['start'] + 0.05, (page, a, b)
        for name in ('Go', 'UI'):
            assert abs(left[name]['required'] - middle[name]['required']) > 1, (page, name, left[name], middle[name])
            widths.append({'page': page, 'label': name, 'englishWidth': left[name]['required'],
                           'chineseWidth': middle[name]['required'], 'allocated': middle[name]['allocated']})
        for row in phases['chinese']:
            if row['kind'] == 'toggle':
                assert row['required'] > 0 and row['start'] >= -0.05, row
                assert row['start'] + row['required'] <= row['allocated'] + 0.05, row
                toggles.append(row)
    assert toggles, 'No actual native toggle paint was measured'
    (out / 'font-layout-boundary.json').write_text(json.dumps({'tabs': widths, 'toggles': toggles,
        'englishMetricsRestored': True, 'tabsDoNotOverlap': True, 'toggleGlyphsInsideThumb': True},
        ensure_ascii=False, indent=2), 'utf-8')


later(initialize, 45)
