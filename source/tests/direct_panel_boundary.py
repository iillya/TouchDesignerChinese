"""Observe user Parameter COMP painting outside TOP cooking, without input."""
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
native.TDCH_WriteDirectPanelText.argtypes = [ctypes.c_wchar_p]
native.TDCH_WritePanelLifecycle.argtypes = [ctypes.c_wchar_p]
native.TDCH_SetEnabled.argtypes = [ctypes.c_int]
for name in ('TDCH_UserPanelRootCount', 'TDCH_UserPanelDirectDrawCount', 'TDCH_ExcludedCount',
             'TDCH_ReplacementCount', 'TDCH_UserPanelOwnerDeleteCount', 'TDCH_UserPanelRootDeleteCount'):
    getattr(native, name).restype = ctypes.c_uint64
if not native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                              str(repository / 'compatibility/native-ui-v1.sig')):
    raise RuntimeError(native.TDCH_Error())

constant = op('/project1').create('constantCHOP', 'user_constant')
parameter = op('/project1').create('parameterCOMP', 'user_parameter_panel')
parameter.par.op = constant.path
original = [(p.name, p.label) for p in constant.pars()]
parameter.openViewer()
result = {'pid': os.getpid(), 'noTOPViewerCreated': not op('/project1').findChildren(type=TOP)}


def paint_snapshot(filename):
    path = out / filename
    native.TDCH_WriteDirectPanelText(str(path))
    return {line.rsplit('\t', 1)[0]: int(line.rsplit('\t', 1)[1])
            for line in path.read_text('utf-8').splitlines()}


def guarded(callback):
    try:
        callback()
    except BaseException:
        (out / 'direct-panel-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def enter_perform():
    global direct_labels, before_perform_draws
    direct_labels = paint_snapshot('direct-panel-text.tsv')
    result['directPaintIncludesEnglishName'] = 'Name' in direct_labels
    result['directPaintExcludesChineseName'] = '名称' not in direct_labels
    parameter.closeViewer()
    before_perform_draws = native.TDCH_UserPanelDirectDrawCount()
    window = op('/perform')
    window.par.winop = parameter.path
    window.par.performance.pulse()
    run(lambda: guarded(check_perform), delayFrames=120)


def check_perform():
    global perform_labels
    perform_labels = paint_snapshot('perform-panel-text.tsv')
    result['enteredPerformMode'] = bool(ui.performMode)
    result['performDraws'] = native.TDCH_UserPanelDirectDrawCount() - before_perform_draws
    result['performPaintIncludesEnglishName'] = perform_labels.get('Name', 0) > direct_labels.get('Name', 0)
    result['performPaintExcludesChineseName'] = '名称' not in perform_labels
    # Exercise the language switch while a user's panel is the active output.
    native.TDCH_SetEnabled(0)
    parameter.par.w = parameter.par.w.eval() + 10
    run(lambda: guarded(return_chinese), delayFrames=30)


def return_chinese():
    native.TDCH_SetEnabled(1)
    parameter.par.w = parameter.par.w.eval() + 10
    run(lambda: guarded(finish), delayFrames=60)


def finish():
    try:
        labels = paint_snapshot('perform-after-switch-text.tsv')
        result.update({'registeredRoots': native.TDCH_UserPanelRootCount(),
                       'directDraws': native.TDCH_UserPanelDirectDrawCount(),
                       'excludedCalls': native.TDCH_ExcludedCount(),
                       'systemReplacements': native.TDCH_ReplacementCount(),
                       'paintIncludesEnglishName': 'Name' in labels,
                       'paintExcludesChineseName': '名称' not in labels,
                       'originalLabelsUnchanged': original == [(p.name, p.label) for p in constant.pars()]})
        result['performModeAfterSwitch'] = bool(ui.performMode)
        result['paintContinuesAfterSwitch'] = labels.get('Name', 0) > perform_labels.get('Name', 0)
        ui.performMode = False
        op('/perform').par.winclose.pulse()
        op('/perform').destroy()
        parameter.destroy()
        run(lambda: guarded(recreate_panel), delayFrames=60)
    except BaseException:
        (out / 'direct-panel-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def recreate_panel():
    global replacement_panel, before_recreated_labels
    result['rootsReleasedAfterDestroy'] = native.TDCH_UserPanelRootCount() == 0
    result['rootCountAfterDestroy'] = native.TDCH_UserPanelRootCount()
    result['ownerDeletesAfterDestroy'] = native.TDCH_UserPanelOwnerDeleteCount()
    result['rootDeletesAfterDestroy'] = native.TDCH_UserPanelRootDeleteCount()
    before_recreated_labels = paint_snapshot('before-recreated-panel.tsv')
    replacement_panel = op('/project1').create('parameterCOMP', 'replacement_panel')
    replacement_panel.par.op = constant.path
    replacement_panel.openViewer()
    run(lambda: guarded(check_recreated_panel), delayFrames=120)


def check_recreated_panel():
    labels = paint_snapshot('recreated-panel-text.tsv')
    result['recreatedPanelPaintsEnglishName'] = labels.get('Name', 0) > before_recreated_labels.get('Name', 0)
    result['recreatedPanelExcludesChineseName'] = '名称' not in labels
    result['recreatedPanelRegistersRoot'] = native.TDCH_UserPanelRootCount() > 0
    replacement_panel.closeViewer()
    replacement_panel.destroy()
    run(lambda: guarded(complete), delayFrames=60)


def complete():
    try:
        result['rootsReleasedAfterRecreation'] = native.TDCH_UserPanelRootCount() == 0
        result['rootCountAfterRecreation'] = native.TDCH_UserPanelRootCount()
        result['ownerDeletesAfterRecreation'] = native.TDCH_UserPanelOwnerDeleteCount()
        result['rootDeletesAfterRecreation'] = native.TDCH_UserPanelRootDeleteCount()
        native.TDCH_WritePanelLifecycle(str(out / 'panel-lifecycle.tsv'))
        (out / 'direct-panel-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        good = all(result[key] for key in ('noTOPViewerCreated', 'registeredRoots', 'directDraws',
            'excludedCalls', 'systemReplacements', 'paintIncludesEnglishName', 'paintExcludesChineseName',
            'originalLabelsUnchanged', 'directPaintIncludesEnglishName', 'directPaintExcludesChineseName',
            'enteredPerformMode', 'performDraws', 'performPaintIncludesEnglishName',
            'performPaintExcludesChineseName', 'performModeAfterSwitch', 'paintContinuesAfterSwitch',
            'rootsReleasedAfterDestroy', 'recreatedPanelPaintsEnglishName', 'recreatedPanelExcludesChineseName',
            'recreatedPanelRegistersRoot', 'rootsReleasedAfterRecreation'))
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if good else 3)
    except BaseException:
        (out / 'direct-panel-error.txt').write_text(traceback.format_exc(), 'utf-8')
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


run(lambda: guarded(enter_perform), delayFrames=120)
