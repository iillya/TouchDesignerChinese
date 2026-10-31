"""Verify scoped built-in labels, same-key user labels and geometry menus.

Run each TDCH_TEST_SCOPED_LABEL_KIND in an owned, disposable host. Resources
are frozen beside the session; no OS input or existing project is accessed.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
build = out.parent
kind = os.environ.get('TDCH_TEST_SCOPED_LABEL_KIND', 'builtin')
assert kind in ('builtin', 'user', 'menu')
user_parameters = [(word, word) for word in
    ('Volume', 'Number', 'Symbol', 'Monitor', 'Negative', 'Key', 'Level', 'Raw', 'Derivative')]
user_parameters += [('Adaptivethresh', 'CALIB_CB_ADAPTIVE_THRESH'),
                    ('Foldertabs', 'folderTabs'), ('Op2dslider0', '2Dslider0'), ('Seg', 'Segment')]
user_labels = tuple(label for _, label in user_parameters)
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
dictionary_path = build / 'translations/dictionary_zh.json'
if kind == 'user':
    # Exact same custom keys are deliberately present in this test dictionary:
    # the custom-template flag, rather than a spelling mismatch, must protect them.
    dictionary_path = out / 'same-key-dictionary.json'
    document = json.loads((build / 'translations/dictionary_zh.json').read_text('utf-8'))
    for key, target in {'Volume|Volume': '音量', 'Number|Number': '数量',
        'Symbol|Symbol': '符号', 'Monitor|Monitor': '显示器', 'Negative|Negative': '负时间码',
        'Key|Key': '键', 'Level|Level': '层级', 'Raw|Raw': '原始数据', 'Seg|Segment': '分段'}.items():
        document['translations']['@tdch-builtin-label-v1:' + key] = target
    dictionary_path.write_text(json.dumps(document, ensure_ascii=False), 'utf-8')
assert native.TDCH_Initialize(str(dictionary_path),
    str(build / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
holder = op('/project1').create('baseCOMP', 'scoped_label_fixture')
holder.allowCooking = False
panel = op('/project1').create('parameterCOMP', 'label_output_reference')
panel.par.w = 1000
panel.par.h = 1400
output = op('/project1').create('opviewerTOP', 'label_output')
output.par.opviewer = panel.path
preferences = {key: ui.preferences[key] for key in ui.preferences}
if kind == 'builtin':
    tasks = [(name, 'volume', 'Volume', '音量') for name in (
        'audiodeviceoutCHOP', 'audiofileinCHOP', 'audiomovieCHOP',
        'audioplayCHOP', 'audiostreaminCHOP')]
    tasks += [('dimensionPOP', 'dim0number', 'Number', '数量'),
              ('groupSOP', 'usenumber', 'Number', '按编号'),
              ('tuioinDAT', 'symbol', 'Symbol', '符号'),
              ('mouseinCHOP', 'monitor', 'Monitor', '显示器'),
              ('timecodeCHOP', 'negativechan', 'Negative', '负值标志'),
              ('examineDAT', 'key', 'Key', '键'),
              ('examineDAT', 'level', 'Level', '层级'),
              ('tuioinDAT', 'raw', 'Raw', '原始数据')]
elif kind == 'menu':
    tasks = [('sprinkleSOP', 'method', 'Volume', 'Volume'),
             ('sprinklePOP', 'method', 'Volume', 'Volume'),
             ('pointgeneratorPOP', 'distribution', 'Volume', 'Volume')]
else:
    tasks = [('baseCOMP', None, None, None)]
index = 0
node = None
before = baseline = previous = None
warmups = stable = 0
results = []
redraw_attempts = {}


def later(callback, frames=20):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'builtin-label-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    return [(p.name, p.label, p.expr, str(p.mode), str(p.val),
             list(p.menuNames or []), list(p.menuLabels or [])) for p in node.pars()]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def records(phase):
    path = out / (str(index) + '-' + phase + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def observed(rows, scope, source, display):
    return any(row['scope'] == scope and row['original'] == source and
               row['display'] == display and row['count'] for row in rows)


def next_case():
    global node, warmups, stable, previous
    panel.par.op = ''
    if node:
        node.destroy()
    if index == len(tasks):
        (out / 'builtin-label-boundary.json').write_text(json.dumps({
            'kind': kind, 'cases': results, 'englishRestored': True,
            'modelsAndPreferencesUnchanged': True, 'nonemptyOutputPixelsUnchanged': True,
            'dictionarySHA256': hashlib.sha256(dictionary_path.read_bytes()).hexdigest(),
            'deferredPaintRetries': redraw_attempts,
            'userParameterKeysAndLabelsChecked': user_parameters if kind == 'user' else [],
        }, ensure_ascii=False, indent=2), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
        return
    node_type, key, source, _ = tasks[index]
    node = holder.create(node_type, 'owned_label_case')
    if kind == 'user':
        page = node.appendCustomPage('User')
        for key, label in user_parameters:
            page.appendFloat(key, label=label)
        node.currentPage = page
    else:
        parameter = getattr(node.par, key)
        if kind == 'menu':
            labels, names = list(parameter.menuLabels), list(parameter.menuNames)
            assert source in labels
            parameter.val = names[labels.index(source)]
        else:
            assert parameter.label == source
        node.currentPage = parameter.page
    panel.par.op = node.path
    native.TDCH_SetEnabled(0)
    node.openParameters()
    warmups = stable = 0
    previous = None
    later(warmup)


def warmup():
    global warmups, stable, previous, before, baseline
    pixels()
    actual = snapshot()
    stable = stable + 1 if actual == previous else 0
    previous = actual
    warmups += 1
    if warmups < 4 or stable < 2:
        assert warmups < 20, 'Fixture did not stabilize'
        later(warmup)
        return
    before, baseline = actual, pixels()
    assert native.TDCH_ClearDisplayRecords()
    # Clearing diagnostics does not invalidate the host's static label caches.
    # Use the language change's normal redraw path, then establish English.
    native.TDCH_SetEnabled(1)
    native.TDCH_SetEnabled(0)
    later(english)


def unchanged():
    assert snapshot() == before
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels() == baseline).all()


def check(rows, chinese):
    if kind == 'user':
        for source in user_labels:
            assert observed(rows, 'parameter-label-custom', source, source), source
        assert all(row['original'] == row['display'] for row in rows
                   if row['scope'] in ('parameter-label-custom', 'parameter-label-output'))
        assert not any(row['scope'] == 'builtin-label-getter' for row in rows)
    else:
        _, _, source, display = tasks[index]
        scope = ('builtin-label-getter' if chinese and kind == 'builtin'
                 else 'choice-paint-system' if kind == 'menu' else 'ui-getter')
        assert observed(rows, scope, source, display if chinese else source), (tasks[index], scope)
    assert not any(row['scope'] == 'output' and row['original'] != row['display'] for row in rows)


def phase_records(phase, chinese, callback):
    rows = records(phase)
    sources = user_labels if kind == 'user' else (tasks[index][2],)
    scopes = ('ui-getter', 'builtin-label-getter', 'choice-paint-system', 'parameter-label-custom')
    unpainted = [source for source in sources if not any(row['scope'] in scopes and
        row['original'] == source and row['count'] for row in rows)]
    key = str(index) + ':' + phase
    if unpainted and redraw_attempts.get(key, 0) < 3:
        redraw_attempts[key] = redraw_attempts.get(key, 0) + 1
        node.openParameters()
        native.TDCH_SetEnabled(0 if chinese else 1)
        native.TDCH_SetEnabled(1 if chinese else 0)
        later(callback)
        return None
    return rows


def english():
    unchanged()
    rows = phase_records('english', False, english)
    if rows is None:
        return
    check(rows, False)
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    unchanged()
    rows = phase_records('chinese', True, chinese)
    if rows is None:
        return
    check(rows, True)
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(0)
    later(restored)


def restored():
    global index
    unchanged()
    rows = phase_records('restored', False, restored)
    if rows is None:
        return
    check(rows, False)
    results.append({'type': tasks[index][0], 'key': tasks[index][1],
                    'source': tasks[index][2], 'display': tasks[index][3]})
    index += 1
    later(next_case, 1)


later(next_case, 30)
