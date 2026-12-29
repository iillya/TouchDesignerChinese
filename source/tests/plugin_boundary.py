"""Automatic Custom OP loading, without an instance or a starter executable."""
import ctypes as C
import json
import os
from pathlib import Path
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
kernel = C.WinDLL('kernel32')
kernel.GetModuleHandleW.argtypes = [C.c_wchar_p]
kernel.GetModuleHandleW.restype = C.c_void_p
attempts = 0
baseline = [(node.path, node.type) for node in op('/project1').children]


def later(callback, frames=10):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'plugin-error.txt').write_text(traceback.format_exc(), 'utf-8')
            kernel.TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def ready():
    global attempts
    attempts += 1
    library = os.environ.get('TDCH_TEST_PLUGIN_LIBRARY', 'TDChinesePlugin.dll')
    adapter = kernel.GetModuleHandleW(library)
    assert adapter, 'The official loader did not load the plugin'
    handle = kernel.GetModuleHandleW('TDChinese.dll')
    assert handle and handle != adapter, 'Adapter must load the shared core'
    native = C.PyDLL('TDChinese.dll', handle=handle)
    native.TDCH_PluginError.restype = C.c_wchar_p
    state = native.TDCH_PluginState()
    (out / 'plugin-progress.json').write_text(json.dumps({
        'state': state, 'attempts': attempts, 'error': native.TDCH_PluginError(),
        'controls': native.TDCH_ControlsReady()}, ensure_ascii=False), 'utf-8')
    assert state >= 0, native.TDCH_PluginError()
    if not native.TDCH_ControlsReady():
        assert attempts < 180, 'Automatic startup did not finish'
        later(ready)
        return
    assert state == 1
    assert [(n.path, n.type) for n in op('/project1').children] == baseline
    assert not any('tdchinese' in n.type.lower() for n in op('/project1').findChildren())
    module = sys.modules['_touchdesigner_chinese_menu']
    assert module._native._handle == handle and module.verify_layout()
    native.TDCH_VerifyDisplayCopy.argtypes = [C.c_char_p, C.c_char_p]
    assert native.TDCH_VerifyDisplayCopy(b'File', '文件'.encode())
    native.TDCH_SetEnabled(0)
    assert native.TDCH_Enabled() == 0
    native.TDCH_SetEnabled(1)
    assert native.TDCH_Enabled() == 1
    import td
    registered = [name for name in dir(td) if name.lower() == 'tdchinesedat']
    (out / 'plugin-types.json').write_text(json.dumps(registered), 'utf-8')
    status = op('/project1').create(getattr(td, registered[0]) if registered else 'tdchineseDAT', 'optional_plugin_status')
    status.cook(force=True)
    assert status['state', 1].val == '1' and status['controls', 1].val == 'ready'
    status.destroy()
    assert native.TDCH_ControlsReady(), 'Deleting the optional status DAT must not disable the global plugin'
    report = {'passed': True, 'hostBuild': str(app.build), 'loadedByOfficialPluginLoader': True,
              'noOperatorInstanceRequired': True, 'projectNodesUnchanged': True,
              'nativeHandleCorrect': True, 'menuLayout': True, 'languageSwitch': True,
              'thinAdapterAndSharedCore': True,
              'optionalStatusDAT': True, 'statusNodeLifetimeIndependent': True,
              'displayCopyAndOutputGuard': True, 'sdkThread': native.TDCH_SdkThread(),
              'windowsThread': native.TDCH_UiThread(), 'systemInputUsed': False}
    (out / 'plugin-boundary.json').write_text(json.dumps(report, indent=2), 'utf-8')
    kernel.TerminateProcess(C.c_void_p(-1), 0)


later(ready, 1)
