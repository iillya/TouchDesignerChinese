"""Verify real launch injection and controls without mouse/keyboard input."""
import ctypes
import json
import os
import traceback
from pathlib import Path
import td

out = Path(os.environ['TDCH_TEST_ROOT'])
kernel = ctypes.WinDLL('kernel32')
kernel.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
kernel.GetModuleHandleW.restype = ctypes.c_void_p
user = ctypes.WinDLL('user32')
user.RegisterWindowMessageW.argtypes = [ctypes.c_wchar_p]
user.PostThreadMessageW.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_size_t, ctypes.c_ssize_t]
user.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_size_t, ctypes.c_ssize_t]
user.GetDlgItem.argtypes = [ctypes.c_void_p, ctypes.c_int]
user.GetDlgItem.restype = ctypes.c_void_p
user.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
user.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_size_t, ctypes.c_ssize_t]
enum_callback = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t)
user.EnumWindows.argtypes = [enum_callback, ctypes.c_ssize_t]
attempts = 0
native = None
assert Path(project.folder).resolve() == out.resolve()
expected = Path(json.loads((out / 'process.json').read_text('utf-8'))['project'])
assert Path(project.name).stem == expected.stem, (project.name, expected.name)
td.root.time.play = False
assert not td.root.time.play
result = {'pid': os.getpid(), 'project': project.name, 'projectFolder': project.folder}
(out / 'launcher-boundary-start.json').write_text(json.dumps(result, indent=2), 'utf-8')


def control_captions():
    owned = []

    @enum_callback
    def visit(window, _):
        pid = ctypes.c_uint32()
        user.GetWindowThreadProcessId(window, ctypes.byref(pid))
        name = ctypes.create_unicode_buffer(128)
        user.GetClassNameW(window, name, len(name))
        if pid.value == os.getpid() and name.value == 'TouchDesignerChinese.LanguageControl':
            owned.append(window)
        return 1

    assert user.EnumWindows(visit, 0) and not owned, 'No floating language window is allowed'
    root = op('/ui/dialogs/mainmenu/tdch_menu_links')
    assert root and root.panelParent() == op('/ui/dialogs/mainmenu/emptypanel')
    captions = []
    for name in ('language', 'author'):
        child = root.op(name)
        assert child and child.par.cursor.eval() == 'linkselect'
        captions.append(child.op('caption').par.text.eval())
    assert captions == ['中/英', 'Bilibili 神说要凑数汉化'], captions
    assert native.TDCH_VerifyControlLayout()
    return root, captions


def wait_for_attachment():
    try:
        _wait_for_attachment()
    except BaseException:
        (out / 'launcher-boundary-error.txt').write_text(traceback.format_exc(), 'utf-8')
        kernel.TerminateProcess(ctypes.c_void_p(-1), 2)


def _wait_for_attachment():
    global attempts, native
    attempts += 1
    (out / 'attachment-entered.json').write_text(json.dumps({'attempt': attempts}), 'utf-8')
    module = kernel.GetModuleHandleW('TDChinese.dll')
    state = {'attempt': attempts, 'module': module}
    if module:
        # The host's bundled ctypes inspects the name even with an existing
        # module handle. Keep the name non-null; this never loads a second DLL.
        native = ctypes.CDLL('TDChinese.dll', handle=module)
        native.TDCH_CommandWindow.restype = ctypes.c_void_p
        state['controlsReady'] = native.TDCH_ControlsReady()
        state['uiThread'] = native.TDCH_UiThread()
        state['language'] = native.TDCH_Language()
        if native.TDCH_ControlsReady() and (out / 'launcher.json').is_file():
            result['launchReport'] = json.loads((out / 'launcher.json').read_text('utf-8'))
            result['uiThreadMatches'] = native.TDCH_UiThread() == user.GetWindowThreadProcessId(native.TDCH_CommandWindow(), None)
            result['sdkThreadMatches'] = native.TDCH_SdkThread() == kernel.GetCurrentThreadId()
            result['startsChinese'] = native.TDCH_Language() == 1
            _, result['initialCaptions'] = control_captions()
            command = user.RegisterWindowMessageW('TouchDesignerChinese.DisplayLanguage.v1')
            result['englishCommandPosted'] = bool(user.PostMessageW(native.TDCH_CommandWindow(), command, 0, 0))
            (out / 'command-posted.json').write_text(json.dumps(result, indent=2), 'utf-8')
            run(check_english, delayFrames=30, delayRef=op.TDResources)
            return
    (out / 'attachment-wait.json').write_text(json.dumps(state, indent=2), 'utf-8')
    if attempts >= 60:
        (out / 'launcher-boundary.json').write_text(json.dumps(result, indent=2), 'utf-8')
        kernel.TerminateProcess(ctypes.c_void_p(-1), 6)
        return
    run(wait_for_attachment, delayFrames=30, delayRef=op.TDResources)


def check_english():
    result['switchesEnglish'] = native.TDCH_Language() == 0
    root, result['englishCaptions'] = control_captions()
    # Exercise the SDK's virtual interaction on the actual native panel.
    # This sends no OS input and only touches this owned hidden test desktop.
    root.op('language').interactMouse(0.5, 0.5, leftClick=1)
    run(finish, delayFrames=30, delayRef=op.TDResources)


def finish():
    result['switchesChinese'] = native.TDCH_Language() == 1
    result['uiControlReady'] = bool(native.TDCH_ControlsReady())
    result['temporaryCopyVerified'] = bool(native.TDCH_VerifyTemporary())
    result['timelineStayedPaused'] = not td.root.time.play
    result['languageButtonFitsClient'] = bool(native.TDCH_VerifyControlLayout())
    _, result['restoredCaptions'] = control_captions()
    (out / 'launcher-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    good = result['launchReport']['state'] == 1 and result['launchReport']['pid'] == os.getpid() and all(
        result[k] for k in ('uiThreadMatches', 'sdkThreadMatches', 'startsChinese', 'switchesEnglish', 'switchesChinese',
                           'uiControlReady', 'temporaryCopyVerified', 'languageButtonFitsClient', 'timelineStayedPaused'))
    kernel.TerminateProcess(ctypes.c_void_p(-1), 0 if good else 3)


wait_for_attachment()
