"""Verify actual YaHei UI glyph drawing, layout, restoration and output isolation.

The underlying factory fixture walks eight pages, compares parameter models and
nonempty user-output pixels, and verifies native tab/toggle dimensions. Observe
the owned font's actual glyph-draw virtual method as well as its getter.
"""
import os
from pathlib import Path

# Verify the normal Slug UI font path. Call observations supplement the
# separate pixel tests and do not establish full-window visual acceptance.
os.environ.pop('TDCH_TEST_HOST_FONTS', None)

fixture = Path(os.environ['TDCH_TEST_SCRIPT']).with_name('font_layout_boundary.py')
source = fixture.read_text('utf-8')
assert source.endswith('later(initialize, 45)\n')
exec(compile(source.rsplit('later(initialize, 45)', 1)[0], str(fixture), 'exec'), globals())
native.TDCH_WriteFontRecords.argtypes = [C.c_wchar_p]
assert native.TDCH_VerifyUIFont() == 1
previous_records = records
font_phases = []
original_chinese = chinese
redraw_attempts = {}


def records(name):
    result = previous_records(name)
    path = out / ('font-' + str(index) + '-' + name + '.jsonl')
    assert native.TDCH_WriteFontRecords(str(path))
    rows = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    font_phases.append({'page': pages[index], 'phase': name, 'rows': rows})
    if name == 'restored' and index == len(pages) - 1:
        verify_fonts()
    return result


def key(row):
    return row['source'], row['display'], row['role'], row['output'], row['chinese']


def chinese():
    # A newly opened floating parameter window can defer its first invalidation
    # while the new font's glyph atlas is populated. Wait for actual display
    # calls instead of treating a timer alone as proof that the page painted.
    unchanged()
    observed = counts(previous_records('font-readiness'))
    expected = {tuplet[0].label for tuplet in factory.customTuplets
                if tuplet[0].page.name == pages[index] and translation(tuplet[0].label)}
    painted = {source for (scope, source, display), count in observed.items()
               if scope in scopes and display == translation(source, scope)
               and count > before.get((scope, source, display), 0)}
    if len(expected & painted) < min(2, len(expected)) and redraw_attempts.get(index, 0) < 3:
        redraw_attempts[index] = redraw_attempts.get(index, 0) + 1
        factory.openParameters()
        native.TDCH_SetEnabled(0)
        native.TDCH_SetEnabled(1)
        later(chinese)
        return
    original_chinese()


def verify_fonts():
    evidence = []
    for page in pages:
        phases = {row['phase']: row['rows'] for row in font_phases if row['page'] == page}
        before = {key(row): row['count'] for row in phases['english']}
        chinese = [row for row in phases['chinese'] if row['count'] > before.get(key(row), 0)]
        assert chinese, page
        for row in chinese:
            if row['output']:
                assert row['source'] == row['display'] and row['sourceFamily'] == row['displayFamily'], row
        glyphs = [row for row in chinese if row['role'] == 'glyph-draw' and row['chinese'] and not row['output']]
        assert glyphs and all(row['displayFamily'] == 'Microsoft YaHei UI' for row in glyphs), (page, chinese)
        tabs = [row for row in chinese if row['role'] == 'tab-font' and row['chinese']]
        assert tabs and all(row['displayFamily'] == 'Microsoft YaHei UI' for row in tabs), (page, chinese)
        previous = {key(row): row['count'] for row in phases['chinese']}
        restored = [row for row in phases['restored'] if row['count'] > previous.get(key(row), 0)
                    and not row['chinese'] and row['role'] == 'look-font']
        assert restored and all(row['source'] == row['display'] and row['sourceFamily'] == row['displayFamily']
                                for row in restored), (page, restored)
        evidence.append({'page': page, 'yaheiGlyphDraws': sum(row['count'] - before.get(key(row), 0) for row in glyphs),
                         'tabFontCopies': len(tabs), 'englishFontRestored': True})
    (out / 'ui-font-boundary.json').write_text(json.dumps({'pages': evidence,
        'actualGlyphDrawFamily': 'Microsoft YaHei UI', 'nativeFontCopyVerified': True,
        'outputFontsPreserved': True, 'deferredPaintRetries': redraw_attempts,
        'layoutAndModelChecks': 'font-layout-boundary.json and factory-palette-boundary.json'},
        ensure_ascii=False, indent=2), 'utf-8')


later(initialize, 45)
