"""Check explicit native header draw arguments, layout and output isolation.

The parameter header's layout getter and explicit UI_Label draw argument must
agree. This checks the actual drawing call, rather than only a translated getter.
"""
import ctypes as C
import json, os, traceback
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
assert Path(project.folder).resolve() == out.resolve()
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
native.TDCH_WriteDisplayMetrics.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(out.parent / 'translations/dictionary_zh.json'),
    str(out.parent / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
node = op('/project1').create('containerCOMP', 'moviePlayer')
node.currentPage = 'Layout'
node.openParameters()
panel = op('/project1').create('parameterCOMP', 'user_header')
panel.par.op = node.path
panel.par.header = True
panel.par.w = 900
panel.par.h = 600
panel.openViewer()
output = op('/project1').create('opviewerTOP', 'user_header_pixels')
output.par.opviewer = panel.path
preferences = {key: ui.preferences[key] for key in ui.preferences}
native.TDCH_SetEnabled(0)
phase = 0
baseline = None
model = None
counts = {}
warmup_image = None
warmup_model = None
stable_checks = 0
warmup_attempts = 0
result = {'phases': []}


def snapshot():
    return [(obj.name, obj.path, [(p.name, p.label, str(p.mode), str(p.val), p.expr)
                                for p in obj.pars()]) for obj in (node, panel, output)]


def pixels():
    output.cook(force=True)
    image = output.numpyArray(delayed=False)
    assert image is not None and image.size and image[..., :3].max() > 0
    return image.copy()


def step():
    global phase, baseline, model, counts, warmup_image, warmup_model, stable_checks, warmup_attempts
    try:
        image = pixels()
        if phase == 0:
            # The first forced Parameter COMP render can still contain zeroed
            # control caches. Require two consecutive unchanged native renders
            # and models before starting any language change.
            current_model = snapshot()
            warmup_attempts += 1
            if warmup_image is not None and (image == warmup_image).all() and current_model == warmup_model:
                stable_checks += 1
            else:
                stable_checks = 0
            warmup_image, warmup_model = image, current_model
            if stable_checks < 2:
                assert warmup_attempts < 8, 'Native header output did not stabilize before language change'
                run(step, delayFrames=60)
                return
            baseline, model = image, snapshot()
        output.save(str(out / ('user-output-' + str(phase) + '.png')))
        if phase > 0:
            assert snapshot() == model, 'Parameter/name models changed'
            assert (image == baseline).all(), 'User header output pixels changed'
        assert preferences == {key: ui.preferences[key] for key in ui.preferences}
        paint_path = out / ('paint-' + str(phase) + '.jsonl')
        metric_path = out / ('metrics-' + str(phase) + '.jsonl')
        assert native.TDCH_WriteHelpText(str(paint_path))
        assert native.TDCH_WriteDisplayMetrics(str(metric_path))
        rows = [json.loads(line) for line in paint_path.read_text('utf-8').splitlines()]
        expected = '容器' if phase == 1 else 'Container'
        fresh = [row for row in rows if row['scope'] == 'cached-label-paint'
                 and row['original'] == 'Container' and row['display'] == expected
                 and row['count'] > counts.get((row['scope'], row['original'], row['display']), 0)]
        assert fresh, ('No fresh explicit parameter header draw', phase, rows)
        metrics = [json.loads(line) for line in metric_path.read_text('utf-8').splitlines()]
        headers = [row for row in metrics if row['kind'] == 'cached-label'
                   and row['original'] == 'Container' and row['display'] == expected
                   and row['chinese'] == (phase == 1) and not row['output']]
        assert headers, ('No header width observation', phase, metrics)
        assert all(0 < row['required'] <= row['allocated'] + 0.1 for row in headers), headers
        result['phases'].append({'phase': phase, 'display': expected, 'headers': headers,
                                'explicitHeaderDrawObserved': True})
        counts = {(r['scope'], r['original'], r['display']): r['count'] for r in rows}
        if phase < 2:
            phase += 1
            native.TDCH_SetEnabled(phase == 1)
            run(step, delayFrames=90)
            return
        result.update(headerDrawAndLayoutAgree=True, parameterAndNameModelsUnchanged=True,
                      baselineStableChecks=stable_checks, warmupAttempts=warmup_attempts,
                      userOutputPixelsUnchanged=True, preferencesUnchanged=True,
                      englishRestored=True, visualScope='Actual header draw argument and glyph width; not full-window pixel acceptance')
        (out / 'cached-label-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)
    except BaseException:
        (out / 'cached-label-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


run(step, delayFrames=180)
