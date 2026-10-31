"""Verify actual network-node paint across all families, restore and model purity."""
import ctypes as C
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
resources = out.parent
assert Path(project.folder).resolve() == out.resolve()
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
native.TDCH_WriteFontRecords.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(resources / 'translations/dictionary_zh.json'),
                             str(resources / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
network = op('/project1')
nodes = [network.create(kind) for kind in ('moviefileinTOP', 'constantCHOP', 'textDAT',
         'constantMAT', 'boxSOP', 'rectanglePOP', 'baseCOMP')]
custom = network.create('nullTOP', 'User_File')
nodes.append(custom)
expected = {node.name: label + node.name[len(node.type):] for node, label in zip(nodes,
            ('视频文件输入', '常量', '文本', '常量', '长方体', '矩形', '基础组件'))}
expected[custom.name] = '空节点 · User_File'
# Sources below are project data even when their words occur in the UI dictionary.
source = network.create('textDAT', 'user_script')
source.text = "op('/project1/%s').name" % nodes[0].name
panel = network.create('textCOMP', 'user_panel')
panel.par.text = 'File'
panel.par.w = 700
panel.par.h = 80
panel.openViewer()
output = network.create('opviewerTOP', 'user_pixels')
output.par.opviewer = panel.path
op('/project1/tdch_bootstrap').nodeX = -10000
for child in network.children:
    child.selected = child in nodes
for index, node in enumerate(nodes):
    node.nodeX = (index % 4) * 300
    node.nodeY = -(index // 4) * 250
nodes[0].current = True
pane = next(p for p in ui.panes if p.type == PaneType.NETWORKEDITOR)
pane.owner = network
pane.homeSelected()
preferences = {key: ui.preferences[key] for key in ui.preferences}
result = {'expected': expected}
baseline = None
model = None


def guarded(function):
    try:
        function()
    except BaseException:
        (out / 'node-caption-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


def model_snapshot():
    return [(node.name, node.path, node.OPType, node.label,
             [(par.name, str(par.mode), str(par.val), par.expr) for par in node.pars()])
            for node in nodes] + [(source.text, panel.par.text.val, output.par.opviewer.val)]


def painted(filename):
    path = out / filename
    assert native.TDCH_WriteHelpText(str(path))
    return {(row['scope'], row['original'], row['display']): row['count']
            for row in map(json.loads, path.read_text('utf-8').splitlines())}


def font_paint(phase):
    path = out / ('font-' + phase + '.jsonl')
    assert native.TDCH_WriteFontRecords(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def font_key(row):
    return row['source'], row['display'], row['role'], row['output'], row['chinese']


def start():
    global baseline, model
    output.cook(force=True)
    baseline = output.numpyArray(delayed=False).copy()
    assert baseline.size and float(baseline.max()) > 0
    model = model_snapshot()
    assert eval(source.text) == nodes[0].name
    result['englishBefore'] = painted('paint-english-before.jsonl')
    result['fontBefore'] = {font_key(row): row['count'] for row in font_paint('english')}
    native.TDCH_SetEnabled(1)
    run(lambda: guarded(chinese), delayFrames=90)


def chinese():
    after = painted('paint-chinese.jsonl')
    result['chinesePaint'] = {name: after.get(('node-caption', name, caption), 0) >
                             result['englishBefore'].get(('node-caption', name, caption), 0)
                             for name, caption in expected.items()}
    result['modelUnchangedChinese'] = model_snapshot() == model
    result['scriptReferenceChinese'] = eval(source.text) == nodes[0].name
    output.cook(force=True)
    result['userOutputUnchangedChinese'] = bool((baseline == output.numpyArray(delayed=False)).all())
    result['chineseRecords'] = after
    fonts = font_paint('chinese')
    fresh = [row for row in fonts if row['count'] > result['fontBefore'].get(font_key(row), 0)]
    captions = [row for row in fresh if row['role'] == 'node-caption-font' and row['chinese']]
    assert captions and all(row['displayFamily'] == 'Microsoft YaHei UI' for row in captions), fresh
    caption_fonts = {row['display'] for row in captions}
    glyphs = [row for row in fresh if row['role'] == 'glyph-draw' and row['chinese']
              and row['source'] in caption_fonts]
    assert glyphs and all(row['displayFamily'] == 'Microsoft YaHei UI' for row in glyphs), fresh
    result['nodeCaptionYaHeiFont'] = True
    result['nodeCaptionFontGlyphDraws'] = sum(row['count'] - result['fontBefore'].get(font_key(row), 0)
                                            for row in glyphs)
    result['fontChinese'] = {font_key(row): row['count'] for row in fonts}
    native.TDCH_SetEnabled(0)
    run(lambda: guarded(finish), delayFrames=90)


def finish():
    after = painted('paint-english-after.jsonl')
    result['englishRestored'] = {name: after.get(('node-caption', name, name), 0) >
                                result['chineseRecords'].get(('node-caption', name, name), 0)
                                for name in expected}
    result['modelUnchangedEnglish'] = model_snapshot() == model
    result['preferencesUnchanged'] = {key: ui.preferences[key] for key in ui.preferences} == preferences
    output.cook(force=True)
    result['userOutputUnchangedEnglish'] = bool((baseline == output.numpyArray(delayed=False)).all())
    fonts = [row for row in font_paint('restored') if row['role'] == 'node-caption-font'
             and not row['chinese'] and row['count'] > result['fontChinese'].get(font_key(row), 0)]
    result['nodeCaptionOriginalFontRestored'] = bool(fonts) and all(
        row['source'] == row['display'] and row['sourceFamily'] == row['displayFamily'] for row in fonts)
    result.pop('fontBefore')
    result.pop('fontChinese')
    result.pop('englishBefore')
    result.pop('chineseRecords')
    valid = all(result['chinesePaint'].values()) and all(result['englishRestored'].values())
    valid = valid and all(value for key, value in result.items() if isinstance(value, bool))
    (out / 'node-caption-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0 if valid else 3)


run(lambda: guarded(start), delayFrames=120)
