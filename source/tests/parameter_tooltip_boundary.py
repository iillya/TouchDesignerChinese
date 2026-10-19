"""Exercise native popup help on an owned private host, without OS input.

Resolve interfaces from the same structural profile as the display patch.
Native help can evaluate Python DATs, so calls made from Python retain its GIL.
"""
import ctypes as C
import json
import os
from pathlib import Path
import re
import struct
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
resources = out.parent
assert all((resources / item).is_file() for item in (
    'translations/dictionary_zh.json', 'compatibility/native-ui-v1.sig',
    'compatibility/palette-ui-v1.templates')), 'Use the frozen native build resources'
sys.path.insert(0, str(repo / 'source/tools'))
sys.dont_write_bytecode = True
from inspect_host import PE
from audit_dictionary import dictionary as read_dictionary

k = C.WinDLL('kernel32')
k.GetModuleHandleW.argtypes = [C.c_wchar_p]
k.GetModuleHandleW.restype = C.c_void_p
k.ReadProcessMemory.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
k.VirtualProtect.argtypes = [C.c_void_p, C.c_size_t, C.c_ulong, C.POINTER(C.c_ulong)]
base = k.GetModuleHandleW('libTD.dll')
module = C.create_unicode_buffer(32768)
k.GetModuleFileNameW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_uint32]
assert k.GetModuleFileNameW(base, module, len(module))
pe = PE(Path(module.value))
profile = (resources / 'compatibility/native-ui-v1.sig').read_text('ascii').splitlines()


def memory(address, size):
    buffer = C.create_string_buffer(size)
    received = C.c_size_t()
    if address and k.ReadProcessMemory(C.c_void_p(-1), address, buffer, size, C.byref(received)) and received.value == size:
        return buffer.raw
    return b''


def qword(address):
    raw = memory(address, 8)
    return struct.unpack('<Q', raw)[0] if raw else 0


def text(address):
    data = qword(address)
    raw = memory(data, 0x38)
    if not raw:
        return ''
    chars = struct.unpack_from('<Q', raw, 0x18)[0]
    size = struct.unpack_from('<Q', raw, 0x30)[0]
    return memory(chars, size).rstrip(b'\0').decode('utf-8') if 0 < size < 16384 else ''


def signature(index):
    expression = b''.join(b'.' if value == '??' else re.escape(bytes([int(value, 16)]))
                          for value in profile[index].split())
    matches = list(re.finditer(expression, pe.data, re.DOTALL))
    assert len(matches) == 1, (index, len(matches))
    return base + pe.rva(matches[0].start())


def rip(instruction, size):
    return instruction + size + struct.unpack('<i', memory(instruction + 3, 4))[0]


def direct(instruction):
    assert memory(instruction, 1) == b'\xe8'
    return instruction + 5 + struct.unpack('<i', memory(instruction + 1, 4))[0]


tables = pe.vtables(r'^\.\?AV(SI_ParmLabel|PSI2_Vector|PSI2_CallbackMenu|si_ParmVecButton|PSI2_ParmOpMenu)@@$', max_methods=138)


def table(name):
    rows = [row for row in tables if row['name'] == '.?AV' + name + '@@' and row['this_offset'] == 0]
    assert len(rows) == 1, name
    return base + rows[0]['rva']


label_table = table('SI_ParmLabel')
vector_table = table('PSI2_Vector')
choice_table = table('PSI2_CallbackMenu')
button_table = table('si_ParmVecButton')
parameter_menu_table = table('PSI2_ParmOpMenu')
getter = signature(0)
Unary = C.PYFUNCTYPE(None, C.c_void_p)
ctor, dtor = Unary(direct(getter + 0x25)), Unary(direct(getter + 0x83))
Help = C.PYFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p)
Show = C.PYFUNCTYPE(None, C.c_void_p, C.c_int)(signature(39))
end = signature(42)
primary_global = rip(signature(40) + 0x13, 8)
secondary_global = rip(signature(41), 7)
owner_global = rip(end + 0xf, 7)
event_global = rip(signature(39) + 0x62, 7)
# The native hide helper clears the same current-owner global. Find that exact
# RIP-relative store, then verify its prologue before calling the helper.
close_candidates = []
for match in re.finditer(rb'\x48\xc7\x05....\x00\x00\x00\x00', pe.data, re.DOTALL):
    address = base + pe.rva(match.start())
    if rip(address, 11) == owner_global:
        function = pe.containing_function(address - base)
        if function and memory(base + function[0], 10) == bytes.fromhex('48 89 5c 24 08 57 48 83 ec 20'):
            close_candidates.append(base + function[0])
assert len(close_candidates) == 1
Close = C.PYFUNCTYPE(None, C.c_void_p, C.c_int)(close_candidates[0])
# A transient native value-popup suppresses extended help. Clear it only in
# this disposable test, restoring it before returning to the event loop.
vector_help = qword(vector_table + 20 * 8)
code = memory(vector_help, 1600)
branch = list(re.finditer(rb'\x41\xf6\x44\x24\x68\x03\x0f\x84....\x48\x83\x3d....\x00', code, re.DOTALL))
assert len(branch) == 1
override_global = rip(vector_help + branch[0].start() + 12, 8)

native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
dictionary_path = resources / 'translations/dictionary_zh.json'
translations = read_dictionary(dictionary_path)
if os.environ.get('TDCH_TEST_TOOLTIP_LONG_TARGET') == '1':
    for source in translations:
        if source.startswith(('The optional first CHOP input on Constant', 'This is used with the second input as described above')):
            translations[source] = '中文边界验证' * 120
    dictionary_path = out / 'long-target-dictionary.json'
    dictionary_path.write_text(json.dumps({'$schema': 'sp-translation-v1', 'language': 'zh-CN',
        'translations': translations}, ensure_ascii=False), 'utf-8')
assert native.TDCH_Initialize(str(dictionary_path), str(resources / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
preferences = {key: ui.preferences[key] for key in ui.preferences}
owners = {}
errors = []
result = []
targets = ('Single Sample', 'Time Slice', 'Sample Rate Match', 'Own tooltip',
           'Snapshot Input', 'Active Needs Current')
corpus_path = os.environ.get('TDCH_TEST_TOOLTIP_CUSTOM_CORPUS')
corpus_sources = list(json.loads(Path(corpus_path).read_text('utf-8'))) if corpus_path else []
assert len(corpus_sources) <= 200 and all(isinstance(s, str) and s in translations for s in corpus_sources)
corpus_labels = {f'Owned tooltip corpus {index}': source for index, source in enumerate(corpus_sources)}
operator_type = os.environ.get('TDCH_TEST_TOOLTIP_TYPE', 'constantCHOP')
all_help = os.environ.get('TDCH_TEST_TOOLTIP_ALL') == '1' or operator_type != 'constantCHOP'
builtin = None
owned_labels = {}
owned_menus = set()
owned_buttons = set()
capture_nodes = []
Update = C.CFUNCTYPE(None, C.c_void_p)
update_slot = label_table + 33 * 8
before = qword(update_slot)
original_update = Update(before)
choice_update_slot = choice_table + 33 * 8
choice_before = qword(choice_update_slot)
# Same verified no-argument Update ABI as the native menu base class.
assert memory(choice_before, 16) == bytes.fromhex('40 53 48 83 ec 20 8b 81 00 01 00 00 48 8b d9 83')
original_choice_update = Update(choice_before)
button_update_slot = button_table + 33 * 8
button_before = qword(button_update_slot)
assert button_before == choice_before
original_button_update = Update(button_before)


def owned_vector(vector):
    if qword(vector) != vector_table or builtin is None:
        return False
    dialog = qword(vector + 0xd0)
    return builtin.id in [struct.unpack('<i', memory(dialog + offset, 4))[0]
                          for offset in (0xc8, 0xe0)]


@Update
def capture_menu(owner):
    try:
        if all_help and owned_vector(qword(owner + 0x320)):
            owned_menus.add(owner)
    except BaseException:
        errors.append(traceback.format_exc())
    original_choice_update(owner)


@Update
def capture_button(owner):
    if all_help:
        # The parameter binding is assigned after this constructor-time Update.
        # Check its exact classes and owned node later, before reading any help.
        owned_buttons.add(owner)
    original_button_update(owner)


@Update
def capture(owner):
    try:
        look = qword(owner + 0x78)
        value = text(look + 0x68)
        vector = qword(owner + 0x100)
        if qword(vector) == vector_table:
            if value in targets or value in corpus_labels:
                owners[value] = owner
            if all_help and builtin is not None:
                dialog = qword(vector + 0xd0)
                identifiers = [struct.unpack('<i', memory(dialog + offset, 4))[0] for offset in (0xc8, 0xe0)]
                if len(capture_nodes) < 10:
                    capture_nodes.append({'label': value, 'dialogNodeIds': identifiers, 'expectedNodeId': builtin.id})
                if builtin.id in identifiers:
                    owned_labels[owner] = value
    except BaseException:
        errors.append(traceback.format_exc())
    original_update(owner)


def replace(value):
    protection = C.c_ulong()
    assert k.VirtualProtect(update_slot, 8, 0x40, C.byref(protection))
    C.c_void_p.from_address(update_slot).value = value
    assert k.VirtualProtect(update_slot, 8, protection.value, C.byref(protection))


def replace_widget(slot, value):
    protection = C.c_ulong()
    assert k.VirtualProtect(slot, 8, 0x40, C.byref(protection))
    C.c_void_p.from_address(slot).value = value
    assert k.VirtualProtect(slot, 8, protection.value, C.byref(protection))


replace(C.cast(capture, C.c_void_p).value)
if all_help:
    replace_widget(choice_update_slot, C.cast(capture_menu, C.c_void_p).value)
    replace_widget(button_update_slot, C.cast(capture_button, C.c_void_p).value)
builtin = op('/project1').create(operator_type, 'builtin_tooltip_fixture')
timeline_paused = operator_type == 'moviefileinTOP' or any(
    str(parameter.mode) == 'ParMode.EXPRESSION' and
    any(reference in str(parameter.expr) for reference in ('me.time.frame', 'me.time.seconds'))
    for parameter in builtin.pars())
if timeline_paused:
    # Import Select operators also default to a frame expression. Pause only
    # this disposable fixture's timeline, preserving expressions and values.
    builtin.time.play = False
    assert not builtin.time.play
page_names = [page.name for page in builtin.pages]
assert page_names
builtin.currentPage = 'Common' if 'Common' in page_names else page_names[0]
builtin.openParameters()


def snapshot(node):
    def evaluated(parameter):
        try:
            return ('value', str(parameter.eval()))
        except td.tdError as error:
            # Some SOP defaults reference an input point that is absent in an
            # empty test fixture. Preserve and compare that evaluation error.
            return ('error', str(error))
    return [(p.name, p.label, p.help, evaluated(p), str(p.expr), str(p.mode)) for p in node.pars()]


def assert_model_unchanged(node, before):
    after = snapshot(node)
    assert before == after, {'parameterChanges': [
        {'before': first, 'after': second} for first, second in zip(before, after) if first != second
    ], 'beforeCount': len(before), 'afterCount': len(after)}


models = snapshot(builtin)
expected_sources = {p.help for p in builtin.pars() if p.label and not p.hidden and p.help in translations
                    and p.help not in ('Help Not Available.', 'Help not available.')}
hidden_sources = {p.help for p in builtin.pars() if p.hidden and p.help in translations} - expected_sources
covered_sources = set()
skipped_sources = []
unexposed_sources = {}


def inspect_unexposed_widget(owner, widget_table, vector, widget_name):
    """Account for metadata help when its real menu widget returns no popup.

    This is reported separately from translated display cases. A nonempty menu
    response cannot satisfy this exclusion, even when its text is untranslated.
    """
    if qword(owner) != widget_table:
        return
    if not owned_vector(vector):
        return
    primary, secondary, event = [C.create_string_buffer(size) for size in (16, 16, 256)]
    ctor(primary)
    ctor(secondary)
    C.c_uint32.from_buffer(event, 0x68).value = 1
    override = qword(override_global)
    C.c_void_p.from_address(override_global).value = 0
    try:
        Help(qword(widget_table + 131 * 8))(owner, primary, secondary, event)
        menu_help, menu_value = text(C.addressof(primary)), text(C.addressof(secondary))
        Help(qword(vector_table + 20 * 8))(vector, primary, secondary, event)
        source = text(C.addressof(primary))
        if source in expected_sources - covered_sources and not menu_help and not menu_value:
            unexposed_sources.setdefault(source, []).append({
                'widgetClass': widget_name, 'nativeWidgetHelp': menu_help,
                'nativeWidgetValue': menu_value, 'nativeVectorHelp': source,
                'nativeParameterIndex': struct.unpack('<i', memory(vector + 0xd8, 4))[0],
            })
    finally:
        C.c_void_p.from_address(override_global).value = override
        dtor(secondary)
        dtor(primary)


def inspect(label, full_help=True, owner=None):
    custom_help = label == 'Own tooltip' or label in corpus_labels
    owner = owner or owners[label]
    assert qword(owner) == label_table and qword(qword(owner + 0x100)) == vector_table
    primary, secondary, event = [C.create_string_buffer(size) for size in (16, 16, 256)]
    ctor(primary)
    ctor(secondary)
    C.c_uint32.from_buffer(event, 0x68).value = int(full_help)
    override = qword(override_global)
    modifiers = C.c_uint32.from_address(event_global + 0x68).value
    C.c_void_p.from_address(override_global).value = 0
    try:
        Help(qword(label_table + 131 * 8))(owner, primary, secondary, event)
        source = text(C.addressof(primary))
        value_source = text(C.addressof(secondary))
        if all_help and full_help and not custom_help and source not in expected_sources:
            skipped_sources.append({'label': label, 'source': source})
            return False
        if all_help and full_help and not custom_help and source in covered_sources:
            return False
        C.c_uint32.from_address(event_global + 0x68).value = (modifiers & ~3) | int(full_help)
        flags_before = memory(owner + 0x71, 1).hex()
        Show(owner, 1)
        assert qword(owner_global) == owner, (label, full_help, source, flags_before,
                                            hex(qword(owner_global)), hex(owner), text(qword(primary_global) + 0x68))
        look = qword(primary_global)
        stored = text(look + 0x68)
        assert stored == source or (stored.endswith('...') and source.startswith(stored[:-3])), (label, stored, source)
        get = C.PYFUNCTYPE(C.c_void_p, C.c_void_p, C.c_void_p)(qword(qword(look) + 25 * 8))
        displays = []
        for mode in (1, 0, 1):
            native.TDCH_SetEnabled(mode)
            temporary = C.create_string_buffer(16)
            get(look, temporary)
            displays.append(text(C.addressof(temporary)))
            dtor(temporary)
            assert text(look + 0x68) == stored
        if full_help and label in corpus_labels:
            assert source == corpus_labels[label], (label, source)
        chinese = translations[source] if full_help and not custom_help else source
        if stored != source and len(chinese) > len(stored) - 3:
            chinese = chinese[:len(stored) - 3] + '...'
        assert displays == [chinese, stored, chinese], (label, displays)
        if value_source:
            value_look = qword(secondary_global)
            value_get = C.PYFUNCTYPE(C.c_void_p, C.c_void_p, C.c_void_p)(qword(qword(value_look) + 25 * 8))
            temporary = C.create_string_buffer(16)
            value_get(value_look, temporary)
            assert text(C.addressof(temporary)) == value_source
            dtor(temporary)
        result.append({'label': label, 'extendedHelp': full_help, 'source': source,
                       'nativeStoredText': stored, 'display': displays,
                       'nativeCacheUnchanged': True, 'valueTooltipUnchanged': True})
        Close(owner, 0)
        assert not qword(owner_global)
        if full_help and not custom_help:
            covered_sources.add(source)
        return True
    finally:
        C.c_uint32.from_address(event_global + 0x68).value = modifiers
        C.c_void_p.from_address(override_global).value = override
        dtor(secondary)
        dtor(primary)


def later(fn):
    def guarded():
        try:
            fn()
        except BaseException:
            errors.append(traceback.format_exc())
            finish()
    # A paused fixture must not also pause this test's scheduler.
    run(guarded, delayFrames=90,
        delayRef=op.TDResources if timeline_paused else root)


def builtin_phase():
    if all_help:
        # Account for empty widgets before Show/Close can recycle inactive
        # parameter controls. Later label checks take precedence over these
        # records, so an empty menu is never counted as a translated popup.
        for owner in list(owned_menus):
            inspect_unexposed_widget(owner, choice_table, qword(owner + 0x320), 'PSI2_CallbackMenu')
        for owner in list(owned_buttons):
            if qword(owner) != button_table:
                continue
            # The button's parameter menu retains the parameter-vector binding
            # even when its disabled container omits its own binding pointer.
            parameter_menu = qword(owner + 0x248)
            if qword(parameter_menu) == parameter_menu_table:
                inspect_unexposed_widget(owner, button_table, qword(parameter_menu + 0xa8), 'si_ParmVecButton')
        for owner, label in list(owned_labels.items()):
            # Closed/recycled controls may remain in the diagnostic map.
            # Validate them before invoking native methods in this owned host.
            if qword(owner) != label_table or qword(qword(owner + 0x100)) != vector_table:
                continue
            if inspect(label, True, owner):
                inspect(label, False, owner)
        for source in covered_sources:
            unexposed_sources.pop(source, None)
        # Check preservation even if metadata coverage is incomplete. A second
        # member of a combined control can have help without its own label.
        assert_model_unchanged(builtin, models)
        assert preferences == {key: ui.preferences[key] for key in ui.preferences}
        assert covered_sources | unexposed_sources.keys() == expected_sources, {
                                                    'missing': sorted(expected_sources - covered_sources - unexposed_sources.keys()),
                                                    'captured': len(owned_labels), 'nodeBindings': capture_nodes}
    else:
        for label in targets[:3] + targets[4:]:
            inspect(label)
            inspect(label, False)
    assert_model_unchanged(builtin, models)
    owners.clear()
    custom = op('/project1').create('baseCOMP', 'custom_tooltip_fixture')
    parameter = custom.appendCustomPage('User Help').appendStr('Owntext', label=targets[3])[0]
    parameter.help = 'File'
    parameter.val = 'File'
    for index, (label, source) in enumerate(corpus_labels.items()):
        parameter = custom.appendCustomPage('User Help').appendStr(f'Owncorpus{index}', label=label)[0]
        parameter.help = source
        parameter.val = 'File'
    custom.currentPage = 'User Help'
    custom.openParameters()
    custom.store('before', snapshot(custom))
    later(custom_phase)


def custom_phase():
    inspect(targets[3])
    inspect(targets[3], False)
    for label in corpus_labels:
        inspect(label)
        inspect(label, False)
    custom = op('/project1/custom_tooltip_fixture')
    assert_model_unchanged(custom, custom.fetch('before'))
    assert_model_unchanged(builtin, models)
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    finish()


def finish():
    replace(before)
    if all_help:
        replace_widget(choice_update_slot, choice_before)
        replace_widget(button_update_slot, button_before)
    native.TDCH_WriteHelpText(str(out / 'tooltip-diagnostics.jsonl'))
    missing_sources = expected_sources - covered_sources - unexposed_sources.keys()
    grouped_missing = [
        {'page': page.name, 'group': group.name, 'displayLabel': group.label,
         'members': [{'parameter': p.name, 'label': p.label, 'help': p.help}
                     for p in group],
         'missingHelp': sorted({p.help for p in group} & missing_sources)}
        for page in builtin.pages for group in page.parGroups
        if len(group) > 1 and any(p.help in missing_sources for p in group)]
    custom = op('/project1/custom_tooltip_fixture')
    models_unchanged = snapshot(builtin) == models and (
        custom is None or snapshot(custom) == custom.fetch('before'))
    preferences_unchanged = preferences == {key: ui.preferences[key] for key in ui.preferences}
    (out / 'parameter-tooltip-boundary.json').write_text(json.dumps(
        {'operatorType': operator_type, 'allTranslatedHelpMode': all_help,
         'fixtureTimelinePaused': timeline_paused,
         'expectedHelpCount': len(expected_sources), 'coveredHelpCount': len(covered_sources),
         'unexposedHelpCount': len(unexposed_sources), 'unexposedHelp': unexposed_sources,
         'hiddenHelpCount': len(hidden_sources), 'hiddenHelp': sorted(hidden_sources),
         'missingHelp': sorted(expected_sources - covered_sources - unexposed_sources.keys()) if all_help else [],
         'groupedMissingHelp': grouped_missing if all_help else [],
         'skippedUntranslatedHelp': skipped_sources,
         'customCorpusSources': len(corpus_sources),
         'customCorpusCases': sum(case['label'] in corpus_labels for case in result),
         'cases': result, 'errors': errors, 'parametersAndHelpUnchanged': models_unchanged,
         'preferencesUnchanged': preferences_unchanged}, ensure_ascii=False, indent=2), 'utf-8')
    valid = (bool(covered_sources) and covered_sources | unexposed_sources.keys() == expected_sources
             if all_help else len(result) == 12 + 2 * len(corpus_sources))
    valid = valid and models_unchanged and preferences_unchanged and sum(
        case['label'] in corpus_labels for case in result) == 2 * len(corpus_sources)
    k.TerminateProcess(C.c_void_p(-1), 0 if valid and not errors else 2)


if timeline_paused:
    def settled_movie_fixture():
        global models
        # Playback stops at the end of the startup frame. Capture the value
        # baseline after that frame, without changing the Index expression.
        assert not builtin.time.play
        models = snapshot(builtin)
        later(builtin_phase)
    run(settled_movie_fixture, delayFrames=2, delayRef=op.TDResources)
else:
    later(builtin_phase)
