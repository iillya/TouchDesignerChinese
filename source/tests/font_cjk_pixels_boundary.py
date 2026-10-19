"""Render Chinese and Latin glyphs through native table looks in an owned host.

Requires -FontPixelProbe. Compare original, private-font and restored pixels,
and preserve Table COMP attribute DATs, strings, parameters and preferences.
Saved Chinese glyph images also require inspection for missing-glyph boxes.
"""
import ctypes as C
import json, os, traceback
from pathlib import Path
import numpy as np

out = Path(os.environ['TDCH_TEST_ROOT'])
assert Path(project.folder).resolve() == out.resolve()
os.environ.pop('TDCH_TEST_HOST_FONTS', None)
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteFontRecords.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(out.parent / 'translations/dictionary_zh.json'),
    str(out.parent / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
network = op('/project1')
panel = network.create('tableCOMP', 'owned_cjk_table')
panel.par.w = 960
panel.par.h = 240
samples = ['中文字体测试', '文件 编辑 帮助 常量 噪波', 'TouchDesigner UI / 12345', '□□□ / □□□']
values = network.create('tableDAT', 'owned_cjk_values')
values.clear()
for sample in samples:
    values.appendRow([sample])
attributes = network.create('tableDAT', 'owned_cjk_attributes')
attributes.clear()
for row in (['type', '', 'label'], ['textlabel', values.path],
            ['fontcolor', '', '1', '1', '1', '1'], ['fontsize', '', '24'],
            ['width', '', '960'], ['height', '', '60']):
    attributes.appendRow(row)
states = network.create('tableDAT', 'owned_cjk_states')
states.clear()
for state in ('default', 'rollover', 'select', 'selectrollover'):
    states.appendRow([state, attributes.path])
cells = network.create('tableDAT', 'owned_cjk_cells')
cells.clear()
for sample in samples:
    cells.appendRow([states.path])
panel.par.values = values.path
panel.par.attributes = cells.path
panel.par.rowattributes = ''
panel.par.colattributes = ''
panel.par.tableattributes = ''
panel.par.tablerows = len(samples)
panel.par.tablecols = 1
panel.openViewer()
output = network.create('opviewerTOP', 'owned_cjk_pixels')
output.par.opviewer = panel.path
output.par.resolutionw = 960
output.par.resolutionh = 240
preferences = {key: ui.preferences[key] for key in ui.preferences}
phase = 0
baseline = None
result = {'samples': samples, 'phases': []}


def model():
    return [(p.name, str(p.mode), str(p.val), p.expr) for p in panel.pars()] + [
        values.text, attributes.text, states.text, cells.text]


expected_model = model()


def step():
    global phase, baseline
    try:
        native.TDCH_SetEnabled(1)
        assert native.TDCH_DiagnosticFontPixels(phase == 1)
        try:
            output.cook(force=True)
            image = output.numpyArray(delayed=False).copy()
            output.save(str(out / ('cjk-' + str(phase) + '.png')))
        finally:
            native.TDCH_DiagnosticFontPixels(0)
        assert model() == expected_model
        assert preferences == {key: ui.preferences[key] for key in ui.preferences}
        assert image.shape == (240, 960, 4), image.shape
        pixels = np.flipud(image)
        rows = []
        for index in range(4):
            y, x = np.where(pixels[index * 60:(index + 1) * 60, :, :3].max(axis=-1) > 0.5)
            row = {'row': index, 'pixels': int(x.size),
                'left': int(x.min()) if x.size else None,
                'right': int(x.max()) if x.size else None}
            rows.append(row)
            # Thin square outlines are a shape control, not a normal text row.
            minimum = 8 if index == 3 else 100
            assert x.size >= minimum and x.min() >= 4 and x.max() <= 955, row
        result['phases'].append({'phase': phase, 'rows': rows})
        if phase == 0:
            baseline = image
        elif phase == 1:
            assert (abs(image - baseline) > 0.02).any(), 'Font path did not affect pixels'
            # Pixel coverage alone cannot establish glyph identity. Inspect the
            # saved Chinese rows separately against the literal square control.
        else:
            assert np.array_equal(image, baseline), 'Original output pixels did not restore'
            native.TDCH_WriteFontRecords(str(out / 'font-records.jsonl'))
            fonts = [json.loads(line) for line in (out / 'font-records.jsonl').read_text('utf-8').splitlines()]
            assert any(row['role'] == 'glyph-draw' and row['output'] and
                       row['displayFamily'] == 'Microsoft YaHei UI' for row in fonts)
            result.update(modelsAndPreferencesUnchanged=True, originalPixelsRestored=True,
                          cjkShapeInspection='saved cjk-1.png; required separately')
            (out / 'font-cjk-pixels-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
            return
        phase += 1
        run(step, delayFrames=60)
    except BaseException:
        (out / 'font-cjk-pixels-error.txt').write_text(traceback.format_exc(), 'utf-8')
        (out / 'font-cjk-pixels-partial.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


run(step, delayFrames=120)
