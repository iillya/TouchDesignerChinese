"""Check explicit diagnostic font fallback with real main UI display boundaries.

Require fresh native look-font calls in Chinese and restored English. Retain
the main fixture's original parameter, preference and output-pixel checks.
These call observations do not replace visual acceptance of the main window.
"""
import os
from pathlib import Path

os.environ['TDCH_TEST_HOST_FONTS'] = '1'
fixture = Path(os.environ['TDCH_TEST_SCRIPT']).with_name('main_ui_boundary.py')
source = fixture.read_text('utf-8')
assert source.endswith('later(warmup, 90)\n')
exec(compile(source.rsplit('later(warmup, 90)', 1)[0], str(fixture), 'exec'), globals())
native.TDCH_WriteFontRecords.argtypes = [C.c_wchar_p]
previous_records = records
font_counts = {}


def records(name):
    rows = previous_records(name)
    path = out / ('fonts-' + name + '.jsonl')
    assert native.TDCH_WriteFontRecords(str(path))
    fonts = [json.loads(line) for line in path.read_text('utf-8').splitlines()]
    fresh = [row for row in fonts if row['count'] > font_counts.get(
        (row['source'], row['display'], row['role'], row['chinese'], row['output']), 0)]
    assert fresh and any(row['role'] == 'look-font' for row in fresh), name
    assert all(row['source'] == row['display'] and
               row['sourceFamily'] == row['displayFamily'] for row in fonts), fonts
    assert not any(row['role'] == 'glyph-draw' for row in fonts), fonts
    for row in fonts:
        font_counts[(row['source'], row['display'], row['role'], row['chinese'], row['output'])] = row['count']
    result['diagnosticFallbackFontPreserved'] = True
    result['fontOverrideDisabled'] = True
    return rows


later(warmup, 90)
