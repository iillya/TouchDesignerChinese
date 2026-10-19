"""Reject invisible or misplaced glyphs in an owned native-menu pixel render.

Requires an external build made with source/build.ps1 -FontPixelProbe. Normal
builds do not export the probe. It changes only its disposable render's font;
system table data, menu commands and ordinary user-output protection remain.
This supplements call records and does not prove full main-window acceptance.
"""
import ctypes as C
import json, os, traceback
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
assert Path(project.folder).resolve() == out.resolve()
os.environ.pop('TDCH_TEST_HOST_FONTS', None)
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteFontRecords.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(out.parent / 'translations/dictionary_zh.json'),
    str(out.parent / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
menu = op('/ui/dialogs/mainmenu/menu/dropdown/list/list')
selector = op('/ui/dialogs/mainmenu/menu/dropDef')
selector.par.Select = 3
menu.openViewer()
output = op('/project1').create('opviewerTOP', 'font_pixel_probe')
output.par.opviewer = menu.path
output.par.resolutionw = 1024
output.par.resolutionh = 720
model = selector.op('item3').text
preferences = {key: ui.preferences[key] for key in ui.preferences}
phase = 0
result = {'diagnosticOnly': True, 'source': menu.path, 'phases': []}


def bounds(image):
    # Each menu row occupies 60 pixels in this fixed-size owned render. The
    # separator lies below row 9's text and is excluded from all text bands.
    import numpy as np
    rows = []
    for index in range(12):
        # TOP numpy rows start at the bottom; inspect in saved-image order.
        band = np.flipud(image)[index * 60:index * 60 + 50, :, :3]
        y, x = np.where(band.max(axis=-1) > 0.5)
        rows.append({'row': index, 'pixels': int(x.size),
            'left': int(x.min()) if x.size else None,
            'right': int(x.max()) if x.size else None})
    return rows


def step():
    global phase
    try:
        native.TDCH_SetEnabled(1)
        assert native.TDCH_DiagnosticFontPixels(phase == 1)
        try:
            output.cook(force=True)
            image = output.numpyArray(delayed=False).copy()
            output.save(str(out / ('host-font.png' if phase == 0 else 'experimental-font.png')))
        finally:
            native.TDCH_DiagnosticFontPixels(0)
        row_bounds = bounds(image)
        result['phases'].append({'phase': phase, 'shape': list(image.shape), 'rows': row_bounds})
        (out / 'font-pixels-boundary.json').write_text(json.dumps(result, indent=2), 'utf-8')
        assert selector.op('item3').text == model
        assert preferences == {key: ui.preferences[key] for key in ui.preferences}
        assert all(row['pixels'] >= 100 and 44 <= row['left'] <= row['right'] <= 974
                   for row in row_bounds), (phase, row_bounds)
        if phase == 0:
            phase = 1
            run(step, delayFrames=60)
            return
        native.TDCH_WriteFontRecords(str(out / 'font-records.jsonl'))
        fonts = [json.loads(line) for line in (out / 'font-records.jsonl').read_text('utf-8').splitlines()]
        assert any(row['role'] == 'glyph-draw' and row['output'] and
                   row['displayFamily'] == 'Microsoft YaHei UI' for row in fonts)
        result.update(parametersAndCommandsUnchanged=True, allTwelveRowsVisibleAndInBounds=True)
        (out / 'font-pixels-boundary.json').write_text(json.dumps(result, indent=2), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
    except BaseException:
        (out / 'font-pixels-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


run(step, delayFrames=120)
