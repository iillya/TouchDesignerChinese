"""Native panel entries inserted after Help; loaded in a private Python module."""
import ctypes as C
import td
import os
from pathlib import Path

OWNER = 'TouchDesignerChinese.Menu.v1'
NAME = 'tdch_menu_links'
MODULE = '_touchdesigner_chinese_menu'
CAPTIONS = ('中/英', 'Bilibili 神说要凑数汉化')
BLUE = (102 / 255, 170 / 255, 1.0)
_native = None
_attempts = 0


def owned_root():
    root = td.op('/ui/dialogs/mainmenu/' + NAME)
    return root if root and root.fetch('tdch.owner', None) == OWNER else None


def active():
    return bool(_native and _native.TDCH_MenuActive())


def update_hover():
    if _native:
        _native.TDCH_PollControls()
    root = owned_root()
    if not root:
        if _native:
            _native.TDCH_MenuReady(0)
        return
    enabled = active() and bool(root.par.display) and bool(root.par.enable)
    for button in root.panelChildren:
        value = int(enabled and bool(button.par.enable) and bool(button.panel.inside))
        if float(button.par.bgalpha) != value:
            button.par.bgalpha = value


def verify_layout():
    root = owned_root()
    menu = td.op('/ui/dialogs/mainmenu/menu')
    wiki = td.op('/ui/dialogs/mainmenu/wiki')
    bar = td.op('/ui/dialogs/mainmenu/emptypanel')
    if not root or not menu or not wiki or not bar or root.panelParent() != bar:
        return False
    panels = bar.panelChildren
    index = panels.index(root)
    if index == 0 or panels[index - 1] != menu or index + 1 >= len(panels) or panels[index + 1] != wiki:
        return False
    buttons = root.panelChildren
    if len(buttons) != 2 or [b.name for b in buttons] != ['language', 'author']:
        return False
    if int(root.par.h) != int(menu.par.h) or int(root.par.h) <= 0 or int(root.par.w) != sum(int(b.par.w) for b in buttons):
        return False
    return all(b.op('caption').par.text.eval() == caption and b.par.cursor.eval() == 'linkselect'
               and b.op('caption').par.clickthrough and int(b.par.w) >= _native.TDCH_MenuWidth(action, float(b.op('caption').par.fontsize))
               and int(b.par.h) == int(root.par.h) and int(b.op('caption').par.h) == int(b.par.h)
               for action, (b, caption) in enumerate(zip(buttons, CAPTIONS), 1))


def report_layout():
    _native.TDCH_MenuLayoutResult(int(verify_layout()))


def release(button):
    root = owned_root()
    if (not root or button.parent() != root or not button.panel.inside
            or not root.par.display or not root.par.enable or not button.par.enable):
        return
    action = button.fetch('tdch.action', 0)
    if action in (1, 2):
        _native.TDCH_MenuActivate(action)


def settings(button):
    root = owned_root()
    if (root and button.parent() == root and button.fetch('tdch.action', 0) == 1
            and button.panel.inside and root.par.display
            and root.par.enable and button.par.enable):
        _native.TDCH_MenuActivate(3)


def install():
    global _attempts
    _attempts += 1
    menu = td.op('/ui/dialogs/mainmenu/menu')
    wiki = td.op('/ui/dialogs/mainmenu/wiki')
    bar = td.op('/ui/dialogs/mainmenu/emptypanel')
    if not menu or not wiki or not bar:
        if _attempts < 120:
            td.run(install, delayFrames=10)
        return
    # Check the actual four-item Help group and native panel parent before
    # attaching anything. Never edit its definitions, commands or shortcuts.
    definition = menu.op('define')
    help_cell = definition['button4', 1] if definition else None
    font_cell = definition['font_size', 1] if definition else None
    if help_cell is None or font_cell is None:
        if _attempts < 120:
            td.run(install, delayFrames=10)
        return
    if help_cell.val != 'Help' or menu.panelParent() != bar or wiki.panelParent() != bar:
        return
    existing = menu.parent().op(NAME)
    if existing:
        if owned_root() == existing:
            _native.TDCH_MenuReady(1)
        return
    root = None
    try:
        font_file = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/msyh.ttc'
        if not font_file.is_file():
            _native.TDCH_MenuReady(0)
            return
        points = float(font_cell)
        widths = [_native.TDCH_MenuWidth(action, points) for action in (1, 2)]
        if any(width <= 0 for width in widths):
            _native.TDCH_MenuReady(0)
            return
        root = menu.parent().create('containerCOMP', NAME)
        root.store('tdch.owner', OWNER)
        root.par.display = False
        root.par.alignorder = (float(menu.par.alignorder) + float(wiki.par.alignorder)) / 2
        root.par.h.expr = "op('/ui/dialogs/mainmenu/menu').par.h"
        root.par.align = 'horizlr'
        root.par.spacing = 0
        root.par.bgalpha = 0
        root.par.cursor = 'pointer'
        for action, caption in enumerate(CAPTIONS, 1):
            # A flat native panel gives QAction-style hover/release semantics;
            # a Button COMP has its own toggle state and opaque button face.
            button = root.create('containerCOMP', 'language' if action == 1 else 'author')
            button.store('tdch.action', action)
            button.par.w = widths[action - 1]
            button.par.h.expr = 'parent().par.h'
            button.par.alignorder = action
            button.par.cursor = 'linkselect'
            button.par.bgalpha = 0
            for channel, blue in zip(('r', 'g', 'b'), BLUE):
                button.par['bgcolor' + channel].expr = "(op('/ui/dialogs/mainmenu/emptypanel').par.bgcolor" + channel + " * 3 + " + repr(blue) + ') / 4'
            for border in ('leftborder', 'rightborder', 'topborder', 'bottomborder'):
                button.par[border] = 'off'
            label = button.create('textCOMP', 'caption')
            label.par.text = caption
            label.par.w.expr = 'parent().par.w'
            label.par.h.expr = 'parent().par.h'
            # Modern Text COMP rendering needs a real font file. A legacy
            # family name can be valid metadata while painting no glyphs.
            label.par.legacyfontselection = False
            label.par.fontfile = font_file.as_posix()
            label.par.fontsize = points
            label.par.fontsizeunits = 'points'
            label.par.alignx = 'center'
            label.par.aligny = 'center'
            label.par.bgalpha = 0
            label.par.clickthrough = True
            label.par.cursor = 'linkselect'
            label.par.fontcolorr, label.par.fontcolorg, label.par.fontcolorb = BLUE
            help_dat = button.create('textDAT', 'help')
            help_dat.text = '切换中英文显示；右键设置快捷键' if action == 1 else '打开汉化作者的 Bilibili 主页'
            button.par.helpdat = help_dat.path
            label.par.helpdat = help_dat.path
            callback = button.create('panelexecuteDAT', 'activate')
            callback.par.language = 'python'
            callback.text = ("def onOnToOff(panelValue):\n"
                             "    import sys\n"
                             "    module = sys.modules.get('" + MODULE + "')\n"
                             "    if module: module.release(me.parent())\n"
                             "    return\n")
            callback.par.panels = button.path
            callback.par.panelvalue = 'lselect'
            callback.par.offtoon = False
            callback.par.ontooff = True
            if action == 1:
                settings_callback = button.create('panelexecuteDAT', 'settings')
                settings_callback.par.language = 'python'
                settings_callback.text = ("def onOffToOn(panelValue):\n"
                                          "    import sys\n"
                                          "    module = sys.modules.get('" + MODULE + "')\n"
                                          "    if module: module.settings(me.parent())\n"
                                          "    return\n")
                settings_callback.par.panels = button.path
                settings_callback.par.panelvalue = 'rselect'
                settings_callback.par.offtoon = True
                settings_callback.par.ontooff = False
            hover = button.create('panelexecuteDAT', 'hover')
            hover.par.language = 'python'
            hover.text = ("def onValueChange(panelValue):\n"
                          "    import sys\n"
                          "    module = sys.modules.get('" + MODULE + "')\n"
                          "    if module: module.update_hover()\n"
                          "    return\n")
            hover.par.panels = button.path
            hover.par.panelvalue = 'inside'
            hover.par.offtoon = False
            hover.par.ontooff = False
            hover.par.valuechange = True
        root.par.w = sum(widths)
        activation = root.create('executeDAT', 'activation')
        activation.par.language = 'python'
        activation.text = ("def onFrameEnd(frame):\n"
                           "    import sys\n"
                           "    module = sys.modules.get('" + MODULE + "')\n"
                           "    if module: module.update_hover()\n"
                           "    return\n")
        activation.par.start = False
        activation.par.create = False
        activation.par.framestart = False
        activation.par.frameend = True
        root.inputCOMPConnectors[0].connect(bar)
        root.par.display = True
        _native.TDCH_MenuReady(1)
    except BaseException:
        if root and root.valid and root.fetch('tdch.owner', None) == OWNER:
            root.destroy()
        _native.TDCH_MenuReady(0)
        raise


def start():
    result = _native.TDCH_SdkInitialize()
    if result == 0:
        td.run(start, delayFrames=10)
    elif result > 0:
        install()


def attach(library_name='TDChinese.dll', native_handle=None):
    global _native
    kernel = C.WinDLL('kernel32')
    kernel.GetModuleHandleW.argtypes = [C.c_wchar_p]
    kernel.GetModuleHandleW.restype = C.c_void_p
    handle = native_handle or kernel.GetModuleHandleW(library_name)
    if not handle:
        return
    # These entry points can call back into the host SDK/Python runtime.
    # Retain the SDK callback's GIL instead of releasing and reacquiring it.
    native = C.PyDLL(library_name, handle=handle)
    native.TDCH_MenuWidth.argtypes = [C.c_int, C.c_double]
    native.TDCH_MenuWidth.restype = C.c_int
    native.TDCH_MenuReady.argtypes = [C.c_int]
    native.TDCH_MenuReady.restype = None
    native.TDCH_MenuLayoutResult.argtypes = [C.c_int]
    native.TDCH_MenuLayoutResult.restype = None
    native.TDCH_MenuActivate.argtypes = [C.c_int]
    native.TDCH_SdkInitialize.argtypes = []
    native.TDCH_SdkInitialize.restype = C.c_int
    native.TDCH_PollControls.argtypes = []
    native.TDCH_PollControls.restype = None
    _native = native
    # The native bootstrap may enter from a Windows startup message while the
    # main window is still being constructed. Create SDK panels on a later
    # TouchDesigner frame, after returning to its own update context.
    td.run(start, delayFrames=1)
