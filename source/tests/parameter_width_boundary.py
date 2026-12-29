"""Compare native and localized parameter-window widths in one owned host.

Run with TDCH_PLUGIN_DISABLED=1 on run_host's private desktop. Long parameter
labels expose UI_Label's pixel/layout-unit mismatch; ordinary dialogs opened
afterward must retain their native minimum width, including English mode.
"""
import sys
sys.dont_write_bytecode = True
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
kernel = C.WinDLL('kernel32')
user = C.WinDLL('user32', use_last_error=True)
kernel.GetCurrentThreadId.restype = W.DWORD
kernel.GetModuleHandleW.argtypes = [W.LPCWSTR]
kernel.GetModuleHandleW.restype = C.c_void_p
user.GetThreadDesktop.argtypes = [W.DWORD]
user.GetThreadDesktop.restype = W.HANDLE
user.GetUserObjectInformationW.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.POINTER(W.DWORD)]
user.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]
user.FindWindowW.restype = W.HWND
user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
user.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
desktop = user.GetThreadDesktop(kernel.GetCurrentThreadId())
desktop_name, required = C.create_unicode_buffer(256), W.DWORD()
assert user.GetUserObjectInformationW(desktop, 2, desktop_name, C.sizeof(desktop_name), C.byref(required))
assert desktop_name.value.startswith('TDChineseTest_')
assert not kernel.GetModuleHandleW('TDChinese.dll'), 'Baseline must not already contain the localization core'
preferences = {key: ui.preferences[key] for key in ui.preferences}
cases = (
    ('short', 'Short', 'Short'),
    ('long-page', 'Long parameter page ' * 12, 'Short'),
    ('long-label', 'Short', 'A long parameter label ' * 20),
    ('chinese-page', '中文页面' * 50, 'Short'),
    ('chinese-label', 'Short', '中文参数' * 50),
)
phases = ('native', 'english', 'chinese')
native = None
index = -1
node = None
records = []
baseline = {}
models = []


def rectangle(operator):
    window = user.FindWindowW('TouchDesigner Window', operator.path)
    owner = W.DWORD()
    assert window and user.GetWindowThreadProcessId(window, C.byref(owner))
    assert owner.value == os.getpid(), 'Never inspect another process window'
    rect = W.RECT()
    assert user.GetWindowRect(window, C.byref(rect))
    return rect.right - rect.left, rect.bottom - rect.top


def step():
    global index, native, node
    try:
        if index >= 0:
            case = cases[index % len(cases)][0]
            phase = phases[index // len(cases)]
            width, height = rectangle(node)
            row = {'phase': phase, 'case': case, 'width': width, 'height': height}
            records.append(row)
            (out / 'parameter-width-progress.json').write_text(json.dumps(records, indent=2), 'utf-8')
            if phase == 'native':
                baseline[case] = width
            elif phase == 'english' or case in ('short', 'long-page', 'chinese-page'):
                assert width == baseline[case], row
        index += 1
        if index == len(cases) * len(phases):
            assert {key: ui.preferences[key] for key in ui.preferences} == preferences
            assert all([(par.name, par.label, par.eval()) for par in obj.customPars] == before
                       for obj, before in models)
            (out / 'parameter-width-boundary.json').write_text(json.dumps({
                'passed': True, 'records': records, 'modelsAndPreferencesUnchanged': True,
            }, ensure_ascii=False, indent=2), 'utf-8')
            kernel.TerminateProcess(C.c_void_p(-1), 0)
            return
        if index == len(cases):
            native = C.CDLL(str(out.parent / 'TDChinese.dll'))
            native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
            native.TDCH_Error.restype = C.c_wchar_p
            assert native.TDCH_Initialize(str(out.parent / 'translations/dictionary_zh.json'),
                                        str(out.parent / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
        if native:
            value = int(index >= len(cases) * 2)
            native.TDCH_SetEnabled(value)
            assert native.TDCH_Enabled() == value
        case, page_name, label = cases[index % len(cases)]
        node = op('/project1').create('baseCOMP', 'width_case' + str(index))
        page = node.appendCustomPage(page_name)
        page.appendFloat('Value', label=label)
        models.append((node, [(par.name, par.label, par.eval()) for par in node.customPars]))
        node.currentPage = page
        node.current = True
        node.openParameters()
        run(step, delayFrames=12)
    except BaseException:
        (out / 'parameter-width-error.txt').write_text(traceback.format_exc(), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 2)


run(step, delayFrames=60)
