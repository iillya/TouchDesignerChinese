"""Help DAT tooltips retain user data through language and source changes.

Runs on an owned, disposable native host without generating OS input.
"""
import sys
import os
import json
import traceback
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(os.environ['TDCH_TEST_SCRIPT']).parent))
from native_tooltip_support import (C, out, pe, base, qword, replace_slot, signature, text, snapshot, ctor, dtor, Help, popup_displays, classof, translations, native, k)

rows = pe.vtables(r'^\.\?AVPAN_Help@@$', max_methods=40)
row = next(r for r in rows if r['name'] == '.?AVPAN_Help@@' and r['this_offset'] == 0)
help_table = base + row['rva']
display_rows = pe.vtables(r'^\.\?AVPAN_Top@@$', max_methods=512)
display_rows = [r for r in display_rows if r['this_offset'] > 0 and len(r['methods']) > 131]
assert len(display_rows) == 1
display_table = base + display_rows[0]['rva']
slot = help_table + 2 * 8
before_init = qword(slot)
Init = C.PYFUNCTYPE(None, C.c_void_p, C.c_void_p)
original_init = Init(before_init)
NodePath = C.PYFUNCTYPE(C.c_void_p, C.c_void_p, C.c_void_p)(signature(9))
objects, errors, cases = {}, [], []
shared_checks = {'userPanelPreserved': False, 'systemPanelTranslated': False}
preferences = {key: ui.preferences[key] for key in ui.preferences}


@Init
def capture_panel(owner, source):
    original_init(owner, source)
    if source:
        objects[owner] = text(NodePath(source + 0x508, source))


replace_slot(slot, C.cast(capture_panel, C.c_void_p).value)
panel = op('/project1').create('buttonCOMP', 'user_tooltip_panel')
source = op('/project1').create('textDAT', 'user_tooltip_text')
source.text = 'File'
panel.par.helpdat = source.path
panel.openViewer()
model = snapshot(panel)


def inspect(expected):
    count = 0
    for owner, path in list(objects.items()):
        if path != source.path or qword(owner) != help_table:
            continue
        C.PYFUNCTYPE(None, C.c_void_p)(qword(help_table + 30 * 8))(owner)
        widget = qword(owner + 0x1f8)
        primary, secondary, event = [C.create_string_buffer(n) for n in (16, 16, 256)]
        ctor(primary)
        ctor(secondary)
        try:
            Help(qword(qword(widget) + 131 * 8))(widget, primary, secondary, event)
            assert text(C.addressof(primary)) == expected
            result = popup_displays(widget, expected)
            assert result['display'] == [expected] * 3
            result['sourcePath'] = path
            cases.append(result)
            count += 1
        finally:
            dtor(secondary)
            dtor(primary)
    assert count and source.text == expected and snapshot(panel) == model


def guarded(callback):
    try:
        callback()
    except BaseException:
        errors.append(traceback.format_exc())
        complete()


def first():
    inspect('File')
    source.text = 'Help Not Available.'
    run(lambda: guarded(changed), delayFrames=60)


def changed():
    inspect('Help Not Available.')
    panel.closeViewer()
    panel.destroy()
    source.destroy()
    run(lambda: guarded(recreate), delayFrames=60)


def recreate():
    global panel, source, model
    objects.clear()
    panel = op('/project1').create('buttonCOMP', 'user_tooltip_panel')
    source = op('/project1').create('textDAT', 'user_tooltip_text')
    source.text = 'Name'
    panel.par.helpdat = source.path
    panel.openViewer()
    model = snapshot(panel)
    run(lambda: guarded(last), delayFrames=180)


def last():
    inspect('Name')
    panel.closeViewer()
    panel.destroy()
    source.destroy()
    run(lambda: guarded(shared_source), delayFrames=60)


def shared_source():
    global shared_dat, shared_user, shared_system, shared_models
    objects.clear()
    fixture = op('/ui/dialogs').create('containerCOMP', 'tdch_shared_help_fixture')
    shared_dat = fixture.create('textDAT', 'shared_help')
    shared_dat.text = 'File'
    shared_user = op('/project1').create('buttonCOMP', 'shared_help_user')
    shared_system = fixture.create('buttonCOMP', 'shared_help_system')
    for button in (shared_user, shared_system):
        button.par.helpdat = shared_dat.path
        button.openViewer()
    shared_models = {button.path: snapshot(button) for button in (shared_user, shared_system)}
    run(lambda: guarded(inspect_shared), delayFrames=180)


def inspect_shared():
    for owner, path in list(objects.items()):
        if path != shared_dat.path or qword(owner) != help_table:
            continue
        C.PYFUNCTYPE(None, C.c_void_p)(qword(help_table + 30 * 8))(owner)
        widget = qword(owner + 0x1f8)
        # Identify the live display owner independently from the file's RTTI.
        # Its event binding is structural now and has no raw signature/slot.
        assert qword(widget) == display_table and classof(widget) == '.?AVPAN_Top@@'
        bound_node = qword(qword(widget + 0x118) + 0xc0)
        assert classof(bound_node) == '.?AVOBJ_Button@@'
        displayed_path = text(NodePath(bound_node + 0x508, bound_node))
        assert displayed_path in shared_models
        result = popup_displays(widget, 'File')
        user = displayed_path == shared_user.path
        assert result['display'] == (['File'] * 3 if user else [translations['File'], 'File', translations['File']])
        shared_checks['userPanelPreserved' if user else 'systemPanelTranslated'] = True
        result.update(sourcePath=path, displayedNodePath=displayed_path)
        cases.append(result)
    assert all(shared_checks.values()) and shared_dat.text == 'File'
    assert shared_models == {button.path: snapshot(button) for button in (shared_user, shared_system)}
    complete()


def complete():
    replace_slot(slot, before_init)
    unchanged = preferences == {key: ui.preferences[key] for key in ui.preferences}
    if not unchanged:
        errors.append('UI preferences changed')
    native.TDCH_WriteHelpText(str(out / 'panel-tooltip-diagnostics.jsonl'))
    (out / 'panel-tooltip-boundary.json').write_text(json.dumps(
        {'cases': cases, 'errors': errors, 'preferencesUnchanged': unchanged,
         'sharedSourceChecks': shared_checks,
         'sourceChangeAndRecreationPassed': len({x['source'] for x in cases}) == 3 and not errors},
        ensure_ascii=False, indent=2), 'utf-8')
    k.TerminateProcess(C.c_void_p(-1), 0 if cases and not errors else 2)


run(lambda: guarded(first), delayFrames=180)
