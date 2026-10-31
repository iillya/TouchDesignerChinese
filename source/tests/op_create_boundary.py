"""Exercise the real OP Create list through its own launch DAT, without input."""
import ctypes
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repository = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
native = ctypes.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
native.TDCH_Error.restype = ctypes.c_wchar_p
native.TDCH_SetEnabled.argtypes = [ctypes.c_int]
native.TDCH_WriteTableText.argtypes = [ctypes.c_wchar_p]
if native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                         str(repository / 'compatibility/native-ui-v1.sig')) != 11:
    raise RuntimeError(native.TDCH_Error())

# The same built-in launch DAT is used by the toolbar. No mouse or key event is
# synthesized; the host initializes its dialog and its ordinary table models.
native.TDCH_SetEnabled(0)
op('/ui/dialogs/menu_op/launch').run('opcreate', ui.panes[0].name, 'plus', '')
family = os.environ.get('TDCH_TEST_OP_CREATE_FAMILY', 'TOP')
family_ready = False

result = {'pid': os.getpid(), 'dialog': '/ui/dialogs/menu_op'}
model_snapshot = {}
summary_snapshot = ''
borrowed = None
baseline = None
help_before = ''
warmups = 0
words = {'Add': '加法', 'Analyze': '分析', 'Blur': '模糊',
         'Anti Alias': '抗锯齿', 'Movie File In': '视频文件输入',
         'Remap': '重映射', 'Screen Grab': '屏幕捕获',
         'Video Device Out': '视频设备输出', 'Level': '色阶', 'Over': '上覆合成',
         'Under': '下覆合成', 'Inside': '内侧合成', 'Outside': '外侧合成',
         'Lookup': '查表映射', 'Notch': 'Notch', 'Null': '空节点', 'SSAO': '屏幕空间环境光遮蔽'}
if family != 'TOP':
    words = {
        'SOP': {'Divide': '多边形分割', 'Project': '曲面投影', 'Profile': '轮廓曲线',
                'Inverse Curve': '曲线逆向运动学'},
        'CHOP': {'Handle': 'IK 控制柄', 'Filter': '滤波', 'Perform': '性能监测', 'Pulse': '脉冲',
                 'Count': '计数', 'Warp': '时间扭曲'},
        'COMP': {'Handle': 'IK 控制柄'},
        'DAT': {'Perform': '性能监测'},
    }.get(family, {})



def guarded(callback):
    try:
        callback()
    except BaseException:
        (out / 'op-create-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def records(filename):
    path = out / filename
    native.TDCH_WriteTableText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def counts(rows, translated):
    return {word: sum(row['count'] for row in rows if row['scope'] == 'system'
                and row['original'] == word
                and row['display'] == (target if translated else word))
            for word, target in words.items()}


def pixels():
    borrowed.cook(force=True)
    image = borrowed.numpyArray(delayed=False)
    if image is None or not image.size:
        raise RuntimeError('Borrowed OP Create grid has no pixels')
    return image.copy()


def prepare():
    global model_snapshot, summary_snapshot, borrowed, help_before, family_ready, words
    if family != 'TOP' and not family_ready:
        choices = op('/ui/dialogs/menu_op/select_available')
        index = next(i for i in range(choices.numRows) if choices[i, 0].val == family)
        op('/ui/dialogs/menu_op/set_current').run(index)
        family_ready = True
        run(lambda: guarded(prepare), delayFrames=30)
        return
    for path in ('/ui/dialogs/menu_op/op_table',
                 '/ui/dialogs/menu_op/nodetable/node_detail'):
        node = op(path)
        if node is None or node.numRows < 2:
            raise RuntimeError('OP Create source model is unavailable: ' + path)
        model_snapshot[path] = node.text
    if os.environ.get('TDCH_TEST_OP_CREATE_ALL') == '1':
        dictionary = json.loads((out.parent / 'translations/dictionary_zh.json').read_text('utf-8'))['translations']
        labels = {row[1].val for row in op('/ui/dialogs/menu_op/op_table').rows()[1:]
                  if row[1].val}
        words = {word: dictionary.get('@tdch-op-caption-v1:' + word,
                    dictionary.get(word, word)) for word in labels}
        result['reviewedCaptions'] = {word: target for word, target in words.items() if word != target}
        result['retainedEnglishCaptions'] = sorted(word for word, target in words.items() if word == target)
    summary_snapshot = op('/ui/dialogs/menu_op/select_sumFromParGrabber').text
    # Normal hover callback updates the help model for the first TOP. Calling
    # the callback uses an index; it does not send input or change translation data.
    op('/ui/dialogs/menu_op/panelexec1').module.valueChange(0)
    help_before = op('/ui/dialogs/menu_op/help').text
    op('/ui/dialogs/menu_op/nodetable').openViewer()
    result['helpModelHasExpectedEnglish'] = help_before == (
        'The Add TOP composites the input images together by adding the pixel values.') if family == 'TOP' else bool(help_before)
    result['family'] = family
    result['originalCreationTypeKey'] = op('/ui/dialogs/menu_op/op_table')[1, 'opType'].val
    borrowed = op('/project1').create('opviewerTOP', 'borrowed_op_create_grid')
    borrowed.par.opviewer = '/ui/dialogs/menu_op/nodetable'
    run(lambda: guarded(warmup), delayFrames=15)


def warmup():
    global warmups
    pixels()
    warmups += 1
    run(lambda: guarded(warmup if warmups < 4 else english), delayFrames=15)


def english():
    global baseline
    baseline = pixels()
    result['englishCounts'] = counts(records('english.jsonl'), False)
    result['noChineseBeforeEnable'] = all(value == 0 for word, value in
        counts(records('english-check.jsonl'), True).items() if words[word] != word)
    native.TDCH_SetEnabled(1)
    run(lambda: guarded(chinese), delayFrames=60)


def chinese():
    image = pixels()
    result['borrowedOutputUnchanged'] = bool((image == baseline).all())
    result['borrowedOutputVisible'] = bool(image[..., :3].max() > 0)
    borrowed.save(str(out / 'borrowed-op-create.png'))
    rows = records('chinese.jsonl')
    result['chineseCounts'] = counts(rows, True)
    result['englishCountsBeforeReturn'] = counts(rows, False)
    native.TDCH_SetEnabled(0)
    run(lambda: guarded(finish), delayFrames=60)


def finish():
    after = counts(records('returned-english.jsonl'), False)
    result['englishReturned'] = all(after[word] > result['englishCountsBeforeReturn'][word]
                                    for word in words)
    result['modelsUnchanged'] = all(op(path).text == original
                                    for path, original in model_snapshot.items())
    result['summaryTableUnchanged'] = (
        op('/ui/dialogs/menu_op/select_sumFromParGrabber').text == summary_snapshot)
    result['helpModelUnchanged'] = op('/ui/dialogs/menu_op/help').text == help_before
    table = op('/ui/dialogs/menu_op/op_table')
    result['creationTypeKeyUnchanged'] = table[1, 'opType'].val == result['originalCreationTypeKey']
    (out / 'op-create-boundary.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    checks = ('helpModelHasExpectedEnglish', 'noChineseBeforeEnable',
              'borrowedOutputUnchanged', 'borrowedOutputVisible', 'englishReturned',
              'modelsUnchanged', 'summaryTableUnchanged', 'helpModelUnchanged',
              'creationTypeKeyUnchanged')
    assert all(result[key] for key in checks), result
    assert all(value > 0 for value in result['englishCounts'].values()), result
    assert all(value > 0 for value in result['chineseCounts'].values()), result
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0)


run(lambda: guarded(prepare), delayFrames=60)
