"""Check selector getter, actual paint width and untouched user/output menus.

Reuse the factory fixture's original-model and nonempty-output comparisons.
Only the first movie-player page is needed for this native selector boundary.
"""
import os
from pathlib import Path

fixture = Path(os.environ['TDCH_TEST_SCRIPT']).with_name('factory_palette_boundary.py')
source = fixture.read_text('utf-8')
assert source.endswith('later(initialize, 45)\n')
exec(compile(source.rsplit('later(initialize, 45)', 1)[0], str(fixture), 'exec'), globals())
assert asset == 'Tools/moviePlayer.tox'
native.TDCH_WriteDisplayMetrics.argtypes = [C.c_wchar_p]
original_records = records
original_chinese = chinese
original_english_again = english_again
metric_phases = {}
redraw_attempts = 0


def initialize():
    global pages
    pages = [factory.customPages[0].name]
    factory.currentPage = pages[0]
    factory.openParameters()
    later(warmup)


def records(phase):
    rows = original_records(phase)
    path = out / ('selector-metrics-' + phase + '.jsonl')
    assert native.TDCH_WriteDisplayMetrics(str(path))
    metrics = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    metric_phases[phase] = metrics
    if phase == 'restored':
        verify_selectors(rows)
    return rows


def chinese():
    global redraw_attempts
    rows = original_records('selector-ready')
    if not any(row['scope'] == 'selector-getter-factory' and row['original'] == 'File Path' and
               row['display'] == translations['File Path'] for row in rows) and redraw_attempts < 3:
        redraw_attempts += 1
        factory.openParameters()
        native.TDCH_SetEnabled(0)
        native.TDCH_SetEnabled(1)
        later(chinese)
        return
    original_chinese()


def english_again():
    rows = original_records('selector-restoration-ready')
    if not any(row['scope'] == 'selector-getter-factory' and row['original'] == row['display'] == 'File Path'
               for row in rows):
        factory.openParameters()
        later(original_english_again)
        return
    original_english_again()


def verify_selectors(rows):
    chinese = metric_phases['chinese']
    translated = [row for row in chinese if row['kind'] == 'selector' and
                  not row['output'] and row['original'] != row['display']]
    assert any(row['original'] == 'File Path' and row['display'] == translations['File Path']
               for row in translated), chinese
    for row in translated:
        assert row['required'] > 0 and row['allocated'] + 0.05 >= row['required'], row
    assert any(row['kind'] == 'selector' and not row['output'] and
               row['original'] == row['display'] == 'File Path' for row in chinese), chinese
    assert all(row['original'] == row['display'] for row in chinese if row['output'])
    assert any(row['scope'] == 'selector-getter-factory' and row['original'] == 'File Path' and
               row['display'] == translations['File Path'] for row in rows), rows
    english = [row for row in metric_phases['restored'] if row['kind'] == 'selector' and not row['output']]
    assert english and all(row['original'] == row['display'] for row in english), english
    (out / 'selector-layout-boundary.json').write_text(json.dumps({
        'translatedSelectors': translated, 'nativeFactoryGetterObserved': True,
        'translatedGlyphsFit': True, 'sameCaptionUserMenuPreserved': True,
        'englishRestored': True, 'outputMenusPreserved': True,
    }, ensure_ascii=False, indent=2), 'utf-8')


later(initialize, 45)
