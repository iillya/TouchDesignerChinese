"""Check whole paragraphs, blank lines, escaped fields and borrowed output pixels."""
import ctypes as C
import json
import os
from pathlib import Path
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from audit_dictionary import dictionary

translations = dictionary(repo / 'translations/dictionary_zh.json')
original = next(source for source in translations if source.startswith('The FBX COMP imports geometry,'))
translated = translations[original]
variants = [('lf', original, translated),
            ('crlf', original.replace('\n', '\r\n'), translated),
            ('blank-line', original.replace('\n', '\n\n'), translated.replace('\n', '\n\n')),
            ('literal-backslashes', r'Paths C:\new\file\tliteral', r'路径 C:\new\file\tliteral')]


test_dictionary = out / 'test-dictionary.json'
document = json.loads((repo / 'translations/dictionary_zh.json').read_text('utf-8'))
for name, source, display in variants[1:]:
    document['translations'][source] = display
test_dictionary.write_text(json.dumps(document, ensure_ascii=False), 'utf-8')
assert all(dictionary(test_dictionary)[source] == display for _, source, display in variants)
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(test_dictionary), str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
op('/ui/dialogs/menu_op/launch').run('opcreate', ui.panes[0].name, 'plus', '')
template = op('/ui/dialogs/menu_op/helptext/text1')
specimen = template.parent().copy(template, name='tdch_multiline_fixture')
specimen.par.type = 'multiline'
specimen.par.w = 850
specimen.par.h = 300
# Copied UI styles reference their original gadget parent. Set only this owned
# fixture's presentation parameters so pixel checks cannot pass on a blank panel.
for name, value in dict(font='Microsoft YaHei UI', fontfile='', fontsize=18,
                        fontsizeunits='panelunits', fontcolorr=1, fontcolorg=1,
                        fontcolorb=1, fontalpha=1, bgcolorr=0, bgcolorg=0,
                        bgcolorb=0, bgalpha=1).items():
    parameter = getattr(specimen.par, name)
    parameter.mode = ParMode.CONSTANT
    parameter.val = value
specimen.par.text = ' '
specimen.openViewer()
custom = op('/project1').copy(specimen, name='user_multiline_fixture')
custom.openViewer()
outputs = {}
for name, target in [('user', custom), ('borrowed', specimen)]:
    output = op('/project1').create('opviewerTOP', name + '_multiline_output')
    output.par.opviewer = target.path
    outputs[name] = output
preferences = {key: ui.preferences[key] for key in ui.preferences}
position = 0
warmups = 0
baseline = {}
blank_pixels = {}
before_chinese = before_english = 0
redraw_attempts = 0
results = []


def normalize(value):
    return value.replace('\r\n', '\n').replace('\r', '\n')


def later(fn, frames=30):
    def guarded():
        try:
            fn()
        except BaseException:
            (out / 'multiline-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def pixels():
    values = {}
    for name, node in outputs.items():
        node.cook(force=True)
        image = node.numpyArray(delayed=False)
        assert image is not None and image.size
        values[name] = image.copy()
    return values


def rows():
    path = out / ('paint-' + str(position) + '.jsonl')
    assert native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def count(values, display):
    return sum(row['count'] for row in values if row['scope'] == 'paint-system' and row['display'] == normalize(display))


def unchanged():
    _, source, _ = variants[position]
    assert specimen.par.text.eval() == source
    assert custom.par.text.eval() == source
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    for name, value in pixels().items():
        assert (value == baseline[name]).all(), (position, name, 'Output pixels changed')


def next_variant():
    global warmups, redraw_attempts
    if position == len(variants):
        finish()
        return
    native.TDCH_SetEnabled(0)
    source = variants[position][1]
    specimen.par.text = source
    custom.par.text = source
    warmups = 0
    redraw_attempts = 0
    later(warmup)


def warmup():
    global warmups, baseline, before_chinese
    pixels()
    warmups += 1
    if warmups < 4:
        later(warmup, 15)
        return
    baseline = pixels()
    for name, image in baseline.items():
        interior = image[4:-4, 4:-4, :3]
        reference = blank_pixels[name][4:-4, 4:-4, :3]
        ink = (abs(interior - reference) > 0.15).any(axis=2)
        assert 200 < int(ink.sum()) < ink.size * 0.30, (position, name, 'No readable text pixels')
    values = rows()
    assert count(values, variants[position][1]) > 0
    before_chinese = count(values, variants[position][2])
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    global before_english, redraw_attempts
    _, source, display = variants[position]
    values = rows()
    if count(values, display) <= before_chinese and redraw_attempts < 3:
        redraw_attempts += 1
        specimen.closeViewer()
        specimen.openViewer()
        later(chinese)
        return
    assert count(values, display) > before_chinese, 'Full Chinese paragraph did not repaint'
    unchanged()
    assert any(row['scope'] == 'paint-user' and row['display'] == normalize(source) for row in values)
    assert any(row['scope'] == 'paint-output' and row['display'] == normalize(source) for row in values)
    assert not any(row['scope'] in ('user', 'output') and row['original'] != row['display'] for row in values)
    before_english = count(values, source)
    redraw_attempts = 0
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    global position, redraw_attempts
    name, source, display = variants[position]
    if count(rows(), source) <= before_english and redraw_attempts < 3:
        redraw_attempts += 1
        specimen.closeViewer()
        specimen.openViewer()
        later(english_again)
        return
    assert count(rows(), source) > before_english, 'Full English paragraph did not repaint'
    unchanged()
    results.append(dict(variant=name, chinesePainted=True, englishRestored=True,
                        originalParametersUnchanged=True, userPixelsUnchanged=True,
                        borrowedPixelsUnchanged=True))
    position += 1
    next_variant()


def finish():
    (out / 'help-multiline-boundary.json').write_text(json.dumps(dict(
        variants=results, preferencesUnchanged=True, legacyBackslashesPreserved=True), indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


def capture_blank():
    global blank_pixels
    blank_pixels = pixels()
    next_variant()


later(capture_blank, 90)
