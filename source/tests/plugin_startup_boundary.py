"""Exercise the adapter's shared-core startup call in an owned real host.

SDK registration has a separate DLL-callback regression. This test avoids the
first-load trust dialog and verifies the subsequent core/SDK bootstrap, rather
than claiming to test the host's automatic Custom OP discovery.
"""
import sys
sys.dont_write_bytecode = True
import ctypes as C
import json
import os
from pathlib import Path
import traceback
import td

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
td.root.time.play = False
assert not td.root.time.play
native = C.PyDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_PluginError.restype = C.c_wchar_p
class PluginApi(C.Structure):
    _fields_ = [('size', C.c_uint), ('abi', C.c_uint), ('version', C.c_char_p),
                ('start', C.c_void_p), ('state', C.c_void_p), ('error', C.c_void_p),
                ('controlsReady', C.c_void_p), ('language', C.c_void_p), ('sdkThread', C.c_void_p)]


native.TDCH_GetPluginApi.argtypes = [C.c_uint]
native.TDCH_GetPluginApi.restype = C.POINTER(PluginApi)
api = native.TDCH_GetPluginApi(1).contents
assert api.size == C.sizeof(PluginApi) and api.abi == 1 and api.start
C.PYFUNCTYPE(None)(api.start)()
kernel = C.WinDLL('kernel32')
baseline = [(n.path, n.type) for n in op('/project1').children]
attempts = 0


def check():
    global attempts
    try:
        attempts += 1
        state = native.TDCH_PluginState()
        assert state >= 0, native.TDCH_PluginError()
        if not native.TDCH_ControlsReady():
            assert attempts < 90, 'Shared plugin startup did not finish while the project was paused'
            run(check, delayFrames=10, delayRef=op.TDResources)
            return
        assert state == 1
        menu = sys.modules['_touchdesigner_chinese_menu']
        assert menu._native._handle == native._handle and menu.verify_layout()
        native.TDCH_SetEnabled(0)
        assert native.TDCH_Enabled() == 0
        native.TDCH_SetEnabled(1)
        assert native.TDCH_Enabled() == 1
        assert [(n.path, n.type) for n in op('/project1').children] == baseline
        assert not td.root.time.play
        (out / 'plugin-startup-boundary.json').write_text(json.dumps({
            'passed': True, 'hostBuild': str(app.build),
            'sharedCoreStartup': True, 'sdkBootstrap': True,
            'menuLayout': True, 'languageToggle': True,
            'projectNodesUnchanged': True, 'timelineStayedPaused': True, 'systemInputUsed': False,
            'automaticCustomOPDiscoveryTested': False,
        }, indent=2), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 0)
    except BaseException:
        (out / 'plugin-startup-error.txt').write_text(traceback.format_exc(), 'utf-8')
        kernel.TerminateProcess(C.c_void_p(-1), 2)


run(check, delayFrames=10, delayRef=op.TDResources)
