"""Collect actual parameter-page paint records in disposable SDK projects.

Use run_host.py, an external TDCH_TEST_ROOT, and an adjacent native test build.
TDCH_TEST_DISPLAY_KIND selects builtin (default) or palette. Optional family,
start and limit variables split large inventories across independent hosts.
The report distinguishes dictionary gaps, excluded paths and unpainted labels.
Static menu choices can also be visited in the disposable project. Empty,
external-device, dynamic, nonconstant and disabled menus are explicitly reported
separately. Hardware choices are inventoried without changing physical devices.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import re
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
build = out.parent
native = C.CDLL(str(build / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
native.TDCH_WriteDisplayMetrics.argtypes = [C.c_wchar_p]
resources = [build / 'translations/dictionary_zh.json', build / 'compatibility/native-ui-v1.sig',
             build / 'compatibility/palette-ui-v1.templates', build / 'TDChinese.dll']
assert all(path.is_file() for path in resources), 'Use a frozen native build with its resources'
resource_hashes = {path.relative_to(build).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in resources}
assert native.TDCH_Initialize(str(resources[0]), str(resources[1])) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
kind = os.environ.get('TDCH_TEST_DISPLAY_KIND', 'builtin')
family = os.environ.get('TDCH_TEST_FAMILY', '')
if kind == 'builtin':
    catalog = [(name, getattr(node_type, '__name__', str(node_type)))
               for name, node_types in sorted(families.items()) for node_type in node_types
               if not family or name == family]
else:
    assert kind == 'palette'
    palette = Path(app.installFolder) / 'Samples/Palette'
    catalog = [('Palette', file.relative_to(palette).as_posix()) for file in sorted(palette.rglob('*.tox'))]
selection = json.loads(os.environ.get('TDCH_TEST_DISPLAY_ITEMS', '[]'))
if selection:
    assert isinstance(selection, list) and all(isinstance(item, str) for item in selection)
    available = {item for _, item in catalog}
    assert set(selection) <= available, sorted(set(selection) - available)
    catalog = [(group, item) for group, item in catalog if item in selection]
start = int(os.environ.get('TDCH_TEST_DISPLAY_START', '0'))
limit = int(os.environ.get('TDCH_TEST_DISPLAY_LIMIT', '0'))
catalog = catalog[start:start + limit] if limit else catalog[start:]
holder = op('/project1').create('baseCOMP', 'display_collection')
holder.allowCooking = False
panel = op('/project1').create('parameterCOMP', 'collection_reference')
panel.par.w = 1000
panel.par.h = 1600
output = op('/project1').create('opviewerTOP', 'collection_output')
output.par.opviewer = panel.path
large_pane = None
if os.environ.get('TDCH_TEST_LARGE_PANE') == '1':
    large_pane = ui.panes.createFloating(type=PaneType.PARAMETERS, name='TDCH_Collection',
        maxWidth=1000, maxHeight=2000, monitorSpanWidth=0.8, monitorSpanHeight=0.95)
preferences = {key: ui.preferences[key] for key in ui.preferences}
position = 0
page_index = 0
node = None
wrapper = None
pages = []
records = []
errors = []
current = None
definitions = None
english_rows = None
chinese_rows = None
extra_chinese_rows = None
chinese_metrics = None
baseline = None
warmups = 0
menu_tasks = []
menu_position = 0
selected_menu = None
menu_original = None
menu_before = None
menu_saved_values = None
warmup_model = None
stable_warmups = 0
warmup_image = None
required_display = json.loads(os.environ.get('TDCH_TEST_REQUIRE_DISPLAY', '{}'))
assert isinstance(required_display, dict) and all(isinstance(k, str) and isinstance(v, str)
    for k, v in required_display.items())
observed_required = set()
readiness_attempts = 0
test_setup = json.loads(os.environ.get('TDCH_TEST_DISPLAY_SETUP', '{}'))
assert isinstance(test_setup, dict) and all(isinstance(k, str) and isinstance(v, dict)
    for k, v in test_setup.items())
visit_menus = os.environ.get('TDCH_TEST_DISPLAY_MENUS', '1') == '1'
collector_hash = hashlib.sha256(Path(os.environ['TDCH_TEST_SCRIPT']).read_bytes()).hexdigest()


def write(name, data):
    (out / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), 'utf-8')


def checkpoint(finished=False):
    write('parameter-display-catalog.json', {'kind': kind, 'family': family, 'start': start,
        'catalogCount': len(catalog), 'components': records, 'errors': errors,
        'finished': finished, 'inputHashes': resource_hashes, 'collectorSHA256': collector_hash,
        'menuChoicesVisited': visit_menus,
        'requiredDisplayTerms': required_display, 'observedRequiredDisplayTerms': sorted(observed_required),
        'unobservedRequiredDisplayTerms': sorted(set(required_display) - observed_required),
        'testSetup': test_setup,
        'scope': 'Actual parameter labels/pages and visited menu choices; unpainted metadata is separate.'})


def later(callback, frames=20):
    def guarded():
        try:
            callback()
        except BaseException:
            write('display-collection-fatal.json', {'error': traceback.format_exc(), 'position': position})
            checkpoint()
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    # Do not evaluate default expressions or change any parameter value.
    return [(par.name, par.label, par.expr, str(par.mode), str(par.val),
             str(par.page.name) if par.page else '', list(par.menuNames or []),
             list(par.menuLabels or [])) for par in node.pars()]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def unchanged():
    actual = snapshot()
    if actual != definitions:
        write('parameter-model-difference.json', {'type': current['type'], 'page': pages[page_index],
            'before': definitions, 'after': actual})
        raise AssertionError((current['type'], pages[page_index], 'Parameter model changed'))
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels() == baseline).all(), (current['type'], pages[page_index], 'User output changed')


def next_node():
    global position, node, wrapper, pages, page_index, current
    panel.par.op = ''
    if wrapper and wrapper.valid:
        wrapper.destroy()
    wrapper = node = None
    if position == len(catalog):
        missing = sorted(set(required_display) - observed_required)
        if missing:
            errors.append({'requiredDisplayTermsNotObserved': missing})
        checkpoint(True)
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0 if not errors else 3)
        return
    selected_family, item = catalog[position]
    position += 1
    try:
        if kind == 'builtin':
            node = wrapper = holder.create(item, 'display_item')
        else:
            wrapper = holder.loadTox((palette / item).as_posix())
            node = wrapper.op(Path(item).stem) or wrapper
            assert node and node.family == 'COMP', item
        current = {'family': selected_family, 'type': item, 'pages': []}
        # Conditional captions must be visited in test-authored states. This
        # only changes toggles in our newly created, non-cooking fixture, before
        # any language baseline; never attach to a user's existing operator.
        setup = test_setup.get(item, {})
        for key, value in setup.items():
            parameter = getattr(node.par, key, None)
            # Par truthiness follows its value: a valid disabled toggle is
            # false. Test existence explicitly before enabling the fixture.
            assert parameter is not None and parameter.isToggle and isinstance(value, bool), (item, key)
            parameter.val = value
        current['testSetup'] = setup
        if large_pane is not None:
            # Point the diagnostic pane at the fixture network and select its
            # test child; its actual displayed target still needs verification.
            node.current = True
            large_pane.owner = node.parent()
            current['parameterPaneBounds'] = {
                'bottomLeft': list(large_pane.bottomLeft), 'topRight': list(large_pane.topRight)}
        pages = [page.name for page in (node.customPages if kind == 'palette' else node.pages)]
        page_index = 0
        panel.par.op = node.path
        later(select_page)
    except BaseException:
        errors.append({'family': selected_family, 'type': item, 'error': traceback.format_exc()})
        checkpoint()
        later(next_node)


def select_page():
    global warmups, menu_tasks, menu_position, selected_menu, warmup_model, stable_warmups, warmup_image
    if page_index == len(pages):
        records.append(current)
        checkpoint()
        write('display-collection-progress.json', {'processed': position, 'total': len(catalog),
            'collected': len(records), 'errors': len(errors), 'pages': sum(len(record['pages']) for record in records)})
        later(next_node, 1)
        return
    native.TDCH_SetEnabled(0)
    node.currentPage = pages[page_index]
    node.openParameters()
    warmups = 0
    warmup_model = None
    warmup_image = None
    stable_warmups = 0
    menu_tasks = []
    menu_position = 0
    selected_menu = None
    later(warmup)


def warmup():
    global warmups, warmup_model, stable_warmups, warmup_image
    image = pixels()
    warmups += 1
    actual = snapshot()
    stable_warmups = stable_warmups + 1 if (actual == warmup_model and
        warmup_image is not None and (image == warmup_image).all()) else 0
    warmup_model = actual
    warmup_image = image
    assert warmups <= 20, (current['type'], 'Host initialization did not settle')
    later(english_start if warmups >= 4 and stable_warmups >= 2 else warmup)


def paint_records():
    path = out / 'paint-current.jsonl'
    assert native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def terms():
    result = {pages[page_index]: {'page'}}
    for par in node.pars():
        if not par.page or par.page.name != pages[page_index] or par.hidden:
            continue
        if par.label:
            result.setdefault(par.label, set()).add('label')
        if par.isMenu:
            # Reading native menu metadata does not select a different value.
            for value in par.menuLabels or []:
                if value:
                    result.setdefault(value, set()).add('menu')
    return result


def relevant(rows, expected):
    return [row for row in rows if row['original'] in expected and row['scope'] in
        ('ui-getter', 'factory-ui-getter', 'builtin-label-getter', 'cached-label-paint', 'label-paint-system',
         'toggle-system', 'choice-paint-system', 'choice-paint-factory', 'choice-paint-custom',
         'parameter-label-paint', 'parameter-label-custom', 'popup-paint-factory', 'popup-paint-builtin',
         'popup-paint-protected', 'popup-getter-factory', 'popup-getter-builtin', 'popup-getter-custom')]


def english_start():
    global definitions, baseline
    definitions = snapshot()
    baseline = pixels()
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    native.TDCH_SetEnabled(0)
    later(english_finish)


def english_finish():
    global english_rows, readiness_attempts
    unchanged()
    expected = terms()
    english_rows = relevant(paint_records(), expected)
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(1)
    readiness_attempts = 0
    later(chinese_finish)


def chinese_finish():
    global chinese_rows, extra_chinese_rows, chinese_metrics, readiness_attempts
    unchanged()
    expected = terms()
    raw_rows = paint_records()
    chinese_rows = relevant(raw_rows, expected)
    # A native control can use a compact caption instead of the metadata label.
    # Retain unmatched UI observations for review, without translating values
    # or falsely attributing that caption to a particular parameter.
    extra_chinese_rows = [row for row in raw_rows if row['original'] not in expected
        and row['scope'] in ('ui-getter', 'builtin-label-getter', 'cached-label-paint', 'label-paint-system',
                            'toggle-system', 'choice-paint-system')]
    pending_sources = {row['original'] for row in english_rows} - {
        row['original'] for row in chinese_rows}
    if pending_sources and readiness_attempts < 3:
        # The native window can defer its first paint while the glyph atlas is
        # populated. One unrelated/shared caption must not end that wait before
        # the controls observed in English have also reached the Chinese phase.
        readiness_attempts += 1
        node.openParameters()
        native.TDCH_SetEnabled(0)
        native.TDCH_SetEnabled(1)
        later(chinese_finish)
        return
    observed_required.update(row['original'] for row in chinese_rows
        if row['original'] in required_display and row['display'] == required_display[row['original']])
    metrics_path = out / 'metrics-current.jsonl'
    assert native.TDCH_WriteDisplayMetrics(str(metrics_path))
    chinese_metrics = [row for line in metrics_path.read_text('utf-8').splitlines()
        if (row := json.loads(line))['original'] in expected and row['original']
        and row['chinese'] and not row['output']]
    assert native.TDCH_ClearDisplayRecords()
    native.TDCH_SetEnabled(0)
    later(restored_finish)


def restored_finish():
    unchanged()
    expected = terms()
    restored = relevant(paint_records(), expected)
    assert all(row['original'] == row['display'] for row in restored), restored
    visible = {row['original'] for row in english_rows + chinese_rows + restored}
    translated = {row['original'] for row in chinese_rows if row['original'] != row['display']}
    restored_sources = {row['original'] for row in restored}
    assert translated <= restored_sources, sorted(translated - restored_sources)
    phase = {'page': pages[page_index], 'english': english_rows, 'chinese': chinese_rows,
        'restored': restored, 'modelsAndPreferencesUnchanged': True, 'userOutputPixelsUnchanged': True,
        'roles': {source: sorted(expected[source]) for source in visible},
        'unpaintedMetadata': sorted(set(expected) - visible)}
    phase['displayMetrics'] = chinese_metrics
    phase['parameterLabels'] = [{'name': par.name, 'label': par.label}
        for par in node.pars() if par.page and par.page.name == pages[page_index] and not par.hidden]
    phase['parameterMenus'] = []
    for par in node.pars():
        if not par.page or par.page.name != pages[page_index] or par.hidden or not par.isMenu:
            continue
        names, labels = list(par.menuNames or []), list(par.menuLabels or [])
        if str(par.mode) == 'ParMode.CONSTANT' and len(names) == len(labels) and str(par.val) in names:
            phase['parameterMenus'].append({'name': par.name, 'display': labels[names.index(str(par.val))]})
    phase['preservedTechnicalValues'] = {}
    for par in node.pars():
        if not par.page or par.page.name != pages[page_index] or par.hidden or not par.isMenu:
            continue
        if 'fontMenuSource' in str(par.menuSource or ''):
            names, labels = list(par.menuNames or []), list(par.menuLabels or [])
            selected = str(par.val)
            label = labels[names.index(selected)] if selected in names and len(names) == len(labels) else selected
            phase['preservedTechnicalValues'][label] = {'parameter': par.name, 'reason': 'font-family-name'}
        # Preserve numeric menu values from actual native metadata, including
        # rhythmic fractions such as 1/16. Do not turn untranslated words into
        # technical values merely because the translation catalog lacks them.
        for label in list(par.menuLabels or []):
            if re.fullmatch(r'[+-]?\d+(?:\.\d+)?(?:/[+-]?\d+(?:\.\d+)?)?', label):
                phase['preservedTechnicalValues'][label] = {
                    'parameter': par.name, 'reason': 'numeric-menu-value'}
    phase['unobservedChineseMetadata'] = sorted(set(expected) - {r['original'] for r in chinese_rows})
    phase['unmatchedChineseDisplay'] = extra_chinese_rows
    phase['groupedParameterMetadata'] = [
        {'group': group.name, 'displayLabel': group.label,
         'parameters': [{'name': parameter.name, 'metadataLabel': parameter.label}
                        for parameter in group]}
        for page in (node.customPages if kind == 'palette' else node.pages)
        if page.name == pages[page_index] for group in page.parGroups if len(group) > 1]
    if selected_menu is not None:
        phase['menuParameter'] = selected_menu.name
        phase['menuKey'] = str(selected_menu.val)
        current['pages'][-1]['menuChoices'].append(phase)
        selected_menu.val = menu_original
        # Changing a test menu can convert dependent numeric parameters (for
        # example Hz versus logarithmic EQ frequency) with float rounding.
        # Restore those *test-authored* changes through the SDK, then still
        # demand exact equality. Never relax the language-phase data checks.
        restored_values = set()
        for attempt in range(3):
            actual = snapshot()
            if actual == menu_before:
                break
            previous = {row[0]: row for row in menu_before}
            for row in actual:
                old = previous.get(row[0])
                if old and old[:4] == row[:4] and old[5:] == row[5:] and old[4] != row[4]:
                    assert row[0] in menu_saved_values, ('Nonconstant dependent value changed', row[0])
                    getattr(node.par, row[0]).val = menu_saved_values[row[0]]
                    restored_values.add(row[0])
        phase['dependentTestValuesRestored'] = sorted(restored_values)
        actual = snapshot()
        if actual != menu_before:
            write('menu-restoration-difference.json', {'type': current['type'], 'page': pages[page_index],
                'parameter': selected_menu.name, 'originalValue': str(menu_original),
                'before': menu_before, 'after': actual})
            raise AssertionError('Menu value was not restored')
        later(next_menu)
        return
    phase['menuChoices'] = []
    phase['unvisitedMenus'] = []
    current['pages'].append(phase)
    if visit_menus:
        for par in node.pars():
            if not par.page or par.page.name != pages[page_index] or par.hidden or not par.isMenu:
                continue
            reason = ('external-device-selection' if par.label in ('Device', 'Driver', 'Audio Device',
                          'Capture Device', 'MIDI Device', 'Video Device', 'Network Interface')
                      else 'dynamic' if par.menuSource else 'nonconstant' if str(par.mode) != 'ParMode.CONSTANT'
                      else 'disabled' if not par.enable else 'readonly' if par.readOnly else '')
            names, labels = list(par.menuNames or []), list(par.menuLabels or [])
            if not reason and (not names or len(names) != len(labels)):
                reason = 'empty-or-mismatched-options'
            if reason:
                phase['unvisitedMenus'].append({'parameter': par.name, 'reason': reason,
                    'source': str(par.menuSource or ''), 'labels': labels})
            else:
                menu_tasks.extend((par.name, name) for name in names if name != str(par.val))
    later(next_menu)


def next_menu():
    global menu_position, selected_menu, menu_original, menu_before, page_index, menu_saved_values
    global warmups, warmup_model, stable_warmups, warmup_image
    selected_menu = None
    if menu_position < len(menu_tasks):
        name, value = menu_tasks[menu_position]
        menu_position += 1
        selected_menu = getattr(node.par, name)
        menu_original = selected_menu.val
        menu_before = snapshot()
        menu_saved_values = {par.name: par.val for par in node.pars() if str(par.mode) == 'ParMode.CONSTANT'}
        selected_menu.val = value
        warmups = 0
        warmup_model = None
        warmup_image = None
        stable_warmups = 0
        later(warmup)
        return
    page_index += 1
    native.TDCH_SetEnabled(0)
    later(select_page, 1)


later(next_node, 30)
