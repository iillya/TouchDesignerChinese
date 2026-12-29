"""Check the port through the host's actual COW getter and output guard."""
import ctypes as C
import json, os
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
build = out.parent
words = build / 'translations/dictionary_zh.json'
fixture = out / 'dictionary-fixture.json'
document = json.loads(words.read_text('utf-8'))
document['translations'].update({
    "The file '%1' cannot be copied to '%2'.": "无法将文件“%1”复制到“%2”。",
    "The file '%1' refers to '%1'.": "文件“%1”指向“%1”。",
    'Parameter Transformations': '参数变换',
})
fixture.write_text(json.dumps(document, ensure_ascii=False), 'utf-8')
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_VerifyDisplayCopy.argtypes = [C.c_char_p, C.c_char_p]
assert native.TDCH_Initialize(str(fixture), str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
cases = [
    ('Display', '显示'),
    ('Layout', '布局'),
    ('Parameters...', '参数…'),
    ('PARAMETERS...', '参数...'),
    ('  &Parameters...\tAlt+P', '  参数…\tAlt+P'),
    ('parameters*', '参数*'),
    ('Undo Create noiseTOP', '撤销 Create noiseTOP'),
    ('Redo Create noiseTOP', '重做 Create noiseTOP'),
    ("The file 'C:/用户/a.toe' cannot be copied to 'D:/Backup/a.toe'.", '无法将文件“C:/用户/a.toe”复制到“D:/Backup/a.toe”。'),
    ("The file 'node1' refers to 'node1'.", '文件“node1”指向“node1”。'),
    ("The file 'node1' refers to 'node2'.", "The file 'node1' refers to 'node2'."),
    ("The file 'a' cannot be copied to 'b' cannot be copied to 'c'.",
     "The file 'a' cannot be copied to 'b' cannot be copied to 'c'."),
    ('Parameter Transformatons', '参数变换'),
    ('Undo /project1/noise1', 'Undo /project1/noise1'),
    ('/project1/Parameters...', '/project1/Parameters...'),
    ('18:27:55 Load errors.', '18:27:55 加载错误。'),
    ('24:00:00 Load errors.', '24:00:00 Load errors.'),
    ('18:60:00 Load errors.', '18:60:00 Load errors.'),
    ('node1 Load errors.', 'node1 Load errors.'),
    ('/project1/Load errors.', '/project1/Load errors.'),
    ('Start:', '开始：'),
    ('TOP', 'TOP'), ('CHOP', 'CHOP'), ('SOP', 'SOP'), ('DAT', 'DAT'),
    ('MAT', 'MAT'), ('COMP', 'COMP'), ('POP', 'POP'), ('Top', '上'),
    ('Level', 'Level'), ('Notch', 'Notch'),
    ('Confirm..', '确认'), ('Save & Quit', '保存并退出'), ('Quit', '退出'),
    ('Save to "tdch_test.toe" before you quit?', '退出前要保存到“tdch_test.toe”吗？'),
    ('Save to "C:/用户/my project.toe" before you quit?', '退出前要保存到“C:/用户/my project.toe”吗？'),
]
cases.extend([
    ('Link Straight', '直线连线'),
    ('Show Data Links', '显示数据关联线'),
    ('Net Overview', '网络概览'),
    ('Color Palette', '调色板'),
    ('Backdrop TOPs', 'TOP 背景预览'),
    ('Backdrop CHOPs', 'CHOP 背景预览'),
    ('Backdrop Geometry', '几何体背景预览'),
    ('Expose All (Nodes/Annotations/Comments)', '显示全部（节点／标注／注释）'),
    ('Hide Selected', '隐藏所选'),
    ('Layout All', '排列全部'),
    ('Layout Selected', '排列所选'),
    ('Layout All and Pack', '排列全部并紧凑排布'),
    ('Layout Horizontally', '水平排列'),
    ('Layout Vertically', '垂直排列'),
    ('Layout in a Grid', '网格排列'),
    ('Layout in Rows of 10', '每行 10 个排列'),
    ('Snap Selected to Grid', '所选对齐网格'),
    ('Snap All to Grid', '全部对齐网格'),
    ('Align to Bounds', '对齐到边界'),
    ('Align and Resize to Bounds', '对齐并调整至边界大小'),
    ('Cascade to Bounds', '在边界内层叠排列'),
])
native.TDCH_VerifyQualifiedCache.argtypes = [C.c_char_p, C.c_char_p, C.c_char_p]
for word, shortcut in [('Volume', 'Ctrl+v'), ('Field', 'Ctrl+f')]:
    qualified = document['translations']['@tdch-factory-text-v1:' + word]
    generic = document['translations'].get(word, '')
    assert qualified != generic
    suffix = '\t' + shortcut
    assert native.TDCH_VerifyQualifiedCache((word + suffix).encode(), (qualified + suffix).encode('utf-8'),
                                           (generic + suffix if generic else '').encode('utf-8'))
# Worker calls cannot mutate UI-owned caches or the display language.
import threading
native.TDCH_SetEnabled(0)
assert native.TDCH_Enabled() == 0
worker = threading.Thread(target=native.TDCH_SetEnabled, args=(1,))
worker.start()
worker.join()
assert native.TDCH_Enabled() == 0
assert native.TDCH_VerifyDisplayCopy(b'File', '文件'.encode('utf-8'))
results = []
for source, expected in cases:
    passed = bool(native.TDCH_VerifyDisplayCopy(source.encode('utf-8'), expected.encode('utf-8')))
    results.append({'source': source, 'expected': expected, 'displayCopyOutputGuardAndEnglishRestored': passed})
(out / 'matching-copy-boundary.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), 'utf-8')
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
native.TDCH_WriteHelpText(str(out / 'matching-captions.jsonl'))
C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0 if all(row['displayCopyOutputGuardAndEnglishRestored'] for row in results) else 2)
