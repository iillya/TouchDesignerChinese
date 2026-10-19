"""Editable-field hint strings must stay original across UI language changes.

Exercise the real field getter with a private documentation-value descriptor.
The widget borrows that descriptor only inside the test call; its original
descriptor, hint binding, selection flags and parameter model are restored.
"""
import sys
import os
import json
import traceback
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(os.environ['TDCH_TEST_SCRIPT']).parent))
from native_tooltip_support import (C, out, pe, base, qword, memory, replace_slot, snapshot, signature, classof, ctor, dtor, Help, popup_displays, vector_table, override_global, text, native, k)

rows = pe.vtables(r'^\.\?AVSI_ParmField@@$', max_methods=160)
row = next(r for r in rows if r['name'] == '.?AVSI_ParmField@@' and r['this_offset'] == 0)
field_table = base + row['rva']
field_slot = field_table + 33 * 8
field_before = qword(field_slot)
Update = C.PYFUNCTYPE(None, C.c_void_p, C.c_int)
original_update = Update(field_before)
owners = set()
errors, cases = [], []
# These verified instructions bound the private test descriptor's fields.
# Production classification uses RTTI inheritance, not these member offsets.
field_getter = qword(field_table + 131 * 8)
function = pe.containing_function(field_getter - base)
assert function and function[0] == field_getter - base
field_code = memory(field_getter, function[1] - function[0])
assert bytes.fromhex('48 8b 87 60 05 00 00') in field_code
assert bytes.fromhex('48 83 bf 88 05 00 00 00') in field_code
assert bytes.fromhex('83 78 68 03') in field_code
assert bytes.fromhex('48 8b 50 48') in field_code


@Update
def capture(owner, reason):
    owners.add(owner)
    original_update(owner, reason)


replace_slot(field_slot, C.cast(capture, C.c_void_p).value)
node = op('/project1').create('baseCOMP', 'editable_hint_fixture')
parameter = node.appendCustomPage('Owned Field').appendStr('Owntext', label='Owned text')[0]
parameter.help = 'File'
parameter.val = 'File'
node.currentPage = 'Owned Field'
node.openParameters()
model = snapshot(node)
preferences = {key: ui.preferences[key] for key in ui.preferences}
Assign = C.PYFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_int64, C.c_int64)(signature(1))


def exercise(owner):
    saved_value, saved_helper = qword(owner + 0x560), qword(owner + 0x588)
    assert classof(saved_value) == '.?AVUI_Value@@'
    raw = memory(saved_value, 0x78)
    assert len(raw) == 0x78
    private = C.create_string_buffer(raw, len(raw))
    word = C.create_string_buffer(16)
    ctor(word)
    Assign(word, b'File', 4, -1)
    C.c_uint32.from_buffer(private, 0x68).value = 3
    C.c_void_p.from_buffer(private, 0x48).value = C.addressof(word)
    C.c_void_p.from_address(owner + 0x560).value = C.addressof(private)
    C.c_void_p.from_address(owner + 0x588).value = 0
    primary, secondary, event = [C.create_string_buffer(n) for n in (16, 16, 256)]
    ctor(primary)
    ctor(secondary)
    try:
        Help(field_getter)(owner, primary, secondary, event)
        assert text(C.addressof(primary)) == 'File' and not text(C.addressof(secondary))
        result = popup_displays(owner, 'File', allow_detached=True)
        assert result['display'] == ['File'] * 3
        cases.append(result)
    finally:
        C.c_void_p.from_address(owner + 0x560).value = saved_value
        C.c_void_p.from_address(owner + 0x588).value = saved_helper
        assert memory(saved_value, 0x78) == raw
        dtor(secondary)
        dtor(primary)
        dtor(word)


def finish():
    replace_slot(field_slot, field_before)
    try:
        for owner in list(owners):
            if qword(owner) != field_table:
                continue
            menu = qword(owner + 0x558)
            if classof(menu) != '.?AVPSI2_ParmOpMenu@@':
                continue
            vector = qword(menu + 0xa8)
            if qword(vector) != vector_table:
                continue
            dialog = qword(vector + 0xd0)
            if node.id not in [C.c_int32.from_address(dialog + offset).value for offset in (0xc8, 0xe0)]:
                continue
            primary, secondary, event = [C.create_string_buffer(n) for n in (16, 16, 256)]
            ctor(primary)
            ctor(secondary)
            C.c_uint32.from_buffer(event, 0x68).value = 1
            override = qword(override_global)
            C.c_void_p.from_address(override_global).value = 0
            try:
                Help(qword(vector_table + 20 * 8))(vector, primary, secondary, event)
                own = text(C.addressof(primary)) == 'File'
            finally:
                C.c_void_p.from_address(override_global).value = override
                dtor(secondary)
                dtor(primary)
            if own:
                exercise(owner)
        assert cases and snapshot(node) == model
        assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    except BaseException:
        errors.append(traceback.format_exc())
    native.TDCH_WriteHelpText(str(out / 'editable-tooltip-diagnostics.jsonl'))
    (out / 'editable-tooltip-boundary.json').write_text(json.dumps(
        {'cases': cases, 'errors': errors, 'parameterModelUnchanged': snapshot(node) == model,
         'documentationValueDescriptorPrivate': True, 'originalDescriptorsRestored': not errors,
         'preferencesUnchanged': preferences == {key: ui.preferences[key] for key in ui.preferences}},
        ensure_ascii=False, indent=2), 'utf-8')
    k.TerminateProcess(C.c_void_p(-1), 0 if cases and not errors else 2)


run(finish, delayFrames=180)
