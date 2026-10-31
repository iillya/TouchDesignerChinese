"""Native menu placement, hover, virtual clicks and captions in an owned host."""
import ctypes as C
import json, os, sys, traceback
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
kernel = C.WinDLL('kernel32')
kernel.GetModuleHandleW.argtypes = [C.c_wchar_p]
kernel.GetModuleHandleW.restype = C.c_void_p
native = module = root = None
attempts = 0
actions = []
focus = [True]
before = None
preferences = None
images = {}


def later(callback, frames=20):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'menu-credit-error.txt').write_text(traceback.format_exc(), 'utf-8')
            kernel.TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def models():
    menu = op('/ui/dialogs/mainmenu/menu')
    return {node.path: node.text for node in menu.findChildren() if node.family == 'DAT'}


def pump_toggle():
    from ctypes import wintypes as W
    user = C.WinDLL('user32')
    user.RegisterWindowMessageW.argtypes = [C.c_wchar_p]
    user.PeekMessageW.argtypes = [C.POINTER(W.MSG), C.c_void_p, C.c_uint, C.c_uint, C.c_uint]
    native.TDCH_CommandWindow.restype = C.c_void_p
    command = user.RegisterWindowMessageW('TouchDesignerChinese.DisplayLanguage.v1')
    message = W.MSG()
    assert user.PeekMessageW(C.byref(message), native.TDCH_CommandWindow(), command, command, 1)


def capture(name):
    view = op('/project1/menu_credit_pixels')
    view.cook(force=True)
    value = view.numpyArray(delayed=False)
    assert value is not None and value.size
    images[name] = value.copy()
    view.save((out / (name + '.png')).as_posix())
    return value


def initialize():
    global attempts, native, module, root, before, preferences
    attempts += 1
    handle = kernel.GetModuleHandleW('TDChinese.dll')
    if not handle:
        assert attempts < 40
        later(initialize)
        return
    native = C.CDLL('TDChinese.dll', handle=handle)
    if not native.TDCH_ControlsReady():
        assert attempts < 40
        later(initialize)
        return
    module = sys.modules['_touchdesigner_chinese_menu']
    root = module.owned_root()
    assert root and module.verify_layout() and native.TDCH_VerifyControlLayout()
    before = models()
    preferences = {key: ui.preferences[key] for key in ui.preferences}
    # Exercise the exact callback with real language routing. The author action
    # alone is intercepted in this disposable fixture, never in the shipped DLL.
    original_activate = module._native.TDCH_MenuActivate
    def activate(action):
        actions.append(action)
        return original_activate(action) if action == 1 else 1
    module._native.TDCH_MenuActivate = activate
    module._native.TDCH_MenuActive = lambda: int(focus[0])
    root.openViewer()
    view = op('/project1').create('opviewerTOP', 'menu_credit_pixels')
    view.name = 'menu_credit_pixels'
    view.par.opviewer = root.path
    view.par.outputresolution = 'custom'
    view.par.resolutionw = int(root.par.w)
    view.par.resolutionh = int(root.par.h)
    root.op('language').interactMouse(-1, -1)
    module.update_hover()
    later(warm_render, 30)


def warm_render():
    # OP Viewer allocates its panel/font render targets on its first cook.
    # Read the settled next frame, as the other host rendering fixtures do.
    capture('warmup')
    later(normal, 30)


def normal():
    pixels = capture('normal')
    # Require painted colored glyphs in both entry rectangles, beyond merely
    # checking their labels in metadata. Alpha may use the host's color space.
    language_width = int(root.op('language').par.w)
    for part in (pixels[:, :language_width, :3], pixels[:, language_width:, :3]):
        blue = (part[..., 2] > part[..., 0] + 0.12) & (part[..., 1] > part[..., 0] + 0.05)
        assert int(blue.sum()) >= 12, 'Caption was not visibly painted in blue'
    language = root.op('language')
    language.interactMouse(0.5, 0.5)
    module.update_hover()
    assert language.panel.inside and float(language.par.bgalpha) == 1
    assert language.par.cursor.eval() == 'linkselect'
    assert op('/ui/dialogs/mainmenu/emptypanel').par.cursor.eval() == 'pointer'
    later(hover)


def hover():
    pixels = capture('hover')
    assert (pixels != images['normal']).any()
    for button in root.panelChildren:
        for channel, blue in zip(('r', 'g', 'b'), module.BLUE):
            base = float(op('/ui/dialogs/mainmenu/emptypanel').par['bgcolor' + channel])
            assert abs(float(button.par['bgcolor' + channel]) - (base * 3 + blue) / 4) < 0.00001
    focus[0] = False
    module.update_hover()
    assert all(float(b.par.bgalpha) == 0 for b in root.panelChildren), 'Deactivation must clear hover'
    focus[0] = True
    language = root.op('language')
    language.interactMouse(-1, -1)
    module.update_hover()
    assert not language.panel.inside and float(language.par.bgalpha) == 0
    later(clicks)


def clicks():
    assert (capture('leave') == images['normal']).all(), 'Leaving must restore the original appearance'
    language, author = root.op('language'), root.op('author')
    # Call the real release callbacks after an input state changed between
    # press and release. A stale event must not toggle or open a link/dialog.
    for button in (language, author):
        button.interactMouse(0.5, 0.5)
        for parameter in (root.par.display, root.par.enable, button.par.enable):
            parameter.val = False
            module.release(button)
            module.settings(button)
            parameter.val = True
        button.interactMouse(-1, -1)
    assert actions == [], actions
    for wanted in (0, 1, 0, 1):
        language.interactMouse(0.5, 0.5, leftClick=1)
        pump_toggle()
        assert native.TDCH_Language() == wanted
    before_actions = len(actions)
    author.interactMouse(0.5, 0.5, left=True)
    author.interactMouse(1.5, 0.5)
    assert len(actions) == before_actions, 'Release outside must cancel activation'
    author.interactMouse(0.5, 0.5, rightClick=1)
    assert len(actions) == before_actions, 'Author link must not activate on right click'
    author.interactMouse(0.5, 0.5, leftClick=1)
    assert actions == [1, 1, 1, 1, 2], actions
    author.interactMouse(-1, -1)
    module.update_hover()
    assert module.verify_layout() and native.TDCH_VerifyControlLayout()
    assert models() == before
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    (out / 'menu-credit-boundary.json').write_text(json.dumps({
        'parent': root.panelParent().path,
        'order': [n.path for n in root.panelParent().panelChildren],
        'captions': [b.op('caption').par.text.eval() for b in root.panelChildren],
        'widths': [int(b.par.w) for b in root.panelChildren], 'height': int(root.par.h),
        'nativeLinkSelectCursor': True, 'nativeParentCursorPreserved': True,
        'blueGlyphsPainted': True, 'nukeHoverBlend': True, 'leaveRestoresAppearance': True,
        'deactivationClearsHover': True, 'actions': actions,
        'outsideReleaseCancels': True, 'authorRightClickDoesNotOpen': True,
        'hiddenDisabledCallbacksIgnored': True,
        'originalMenuCommandsAndDefinitionsUnchanged': True, 'preferencesUnchanged': True,
        'authorOpeningInterceptedOnlyInFixture': True,
    }, ensure_ascii=False, indent=2), 'utf-8')
    kernel.TerminateProcess(C.c_void_p(-1), 0)


later(initialize, 45)
