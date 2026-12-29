"""Walk a real factory component's parameter pages without operating OS input.

Compare display records and untouched parameter models, a lookalike user menu,
and nonempty referenced user-output pixels in both display languages.
"""
import ctypes as C
import json
import os
from pathlib import Path
import sys
import traceback

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0, str(repo / 'source/tools'))
from audit_dictionary import dictionary
resources = Path(os.environ.get('TDCH_TEST_RESOURCE_ROOT', str(out.parent)))
assert all((resources / name).is_file() for name in (
    'translations/dictionary_zh.json', 'compatibility/native-ui-v1.sig',
    'compatibility/palette-ui-v1.templates')), 'Use frozen native build resources'
translations = dictionary(resources / 'translations/dictionary_zh.json')
native = C.CDLL(str(resources / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(resources / 'translations/dictionary_zh.json'),
                             str(resources / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
asset = os.environ.get('TDCH_TEST_PALETTE_ASSET', 'Tools/moviePlayer.tox')
holder = op('/project1').create('baseCOMP', 'factory_fixture')
holder.allowCooking = False
wrapper = holder.loadTox((Path(app.installFolder) / 'Samples/Palette' / asset).as_posix())
factory = wrapper.op(Path(asset).stem)
assert factory and factory.family == 'COMP'
factory.openParameters()
user = op('/project1').create('baseCOMP', 'moviePlayer')
page = user.appendCustomPage('User')
menu = page.appendMenu('Sourcetype', label='Source Type')[0]
menu.menuNames = ['filepath', 'mvspec']
menu.menuLabels = ['File Path', 'Movie Spec COMP']
menu.val = 'filepath'
user.currentPage = page
user.openParameters()
panel = op('/project1').create('parameterCOMP', 'referenced_factory_parameters')
panel.par.op = factory.path
panel.par.w = 700
panel.par.h = 700
output = op('/project1').create('opviewerTOP', 'user_output')
output.par.opviewer = panel.path
preferences = {key: ui.preferences[key] for key in ui.preferences}
pages = []
index = 0
before = None
models = None
baseline = None
results = []
warmups = 0
scopes = ('ui-getter', 'choice-paint-factory', 'factory-ui-getter')


def translation(source, scope='factory-ui-getter'):
    return translations.get(source) or (translations.get('@tdch-factory-text-v1:' + source)
        if scope in ('factory-ui-getter', 'choice-paint-factory') else None)


def later(callback, frames=20):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'factory-palette-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)


def snapshot():
    return [(node.id, node.name, node.path, [(par.name, par.label, str(par.mode), par.expr,
        str(par.eval()) if str(par.mode) == 'ParMode.CONSTANT' else None,
        list(par.menuNames or []), list(par.menuLabels or [])) for par in node.pars()])
        for node in (factory, user)]


def pixels():
    output.cook(force=True)
    value = output.numpyArray(delayed=False)
    assert value is not None and value.size and value[..., :3].max() > 0
    return value.copy()


def records(phase):
    path = out / (str(index) + '-' + phase + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def counts(rows):
    return {(row['scope'], row['original'], row['display']): row['count'] for row in rows}


def unchanged():
    assert snapshot() == models
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    current = pixels()
    if not (current == baseline).all():
        import numpy as np
        np.save(out / ('pixels-' + str(index) + '-before.npy'), baseline)
        np.save(out / ('pixels-' + str(index) + '-after.npy'), current)
        records('pixel-difference')
        different = np.argwhere((current != baseline).any(axis=2))
        raise AssertionError({'differentPixels': len(different), 'bounds': [different.min(axis=0).tolist(), different.max(axis=0).tolist()]})


def initialize():
    global pages
    pages = [page.name for page in factory.customPages]
    assert pages
    factory.currentPage = pages[0]
    factory.openParameters()
    later(warmup)


def warmup():
    global warmups
    pixels()
    warmups += 1
    later(english if warmups >= 4 else warmup, 15)


def english():
    global before, models, baseline
    models = snapshot()
    baseline = pixels()
    before = counts(records('english'))
    native.TDCH_SetEnabled(1)
    later(chinese)


def chinese():
    unchanged()
    rows = records('chinese')
    after = counts(rows)
    painted = [(scope, source, display) for (scope, source, display), count in after.items()
               if scope in scopes and count > before.get((scope, source, display), 0)]
    known = [(scope, source, display) for scope, source, display in painted if translation(source, scope)]
    assert known, {'page': pages[index], 'painted': painted}
    assert all(display == translation(source, scope) for scope, source, display in known), known
    page_labels = {tuplet[0].label for tuplet in factory.customTuplets
                   if tuplet[0].page.name == pages[index] and translation(tuplet[0].label)}
    visible_page_labels = page_labels & {source for scope, source, display in known}
    assert len(visible_page_labels) >= min(2, len(page_labels)), {
        'page': pages[index], 'expectedLabels': sorted(page_labels), 'painted': painted}
    if index == 0 and asset == 'Tools/moviePlayer.tox':
        for source in ('Source Type', 'File Path', 'Movie Spec', 'On Source Change',
                       'Open Movie Parameters', 'Initialize Time (sec)', 'Go Back to Prev Mv'):
            assert any(original == source and display == translations[source]
                       for scope, original, display in painted), (source, painted)
        assert any(scope == 'choice-paint-factory' and source == 'File Path'
                   and display == translations[source] for scope, source, display in painted), painted
    # A same-named component with the same selected caption but a different
    # complete parameter definition must remain outside the factory boundary.
    assert after.get(('choice-paint-custom', 'File Path', 'File Path'), 0) > before.get(
        ('choice-paint-custom', 'File Path', 'File Path'), 0)
    assert all(row['original'] == row['display'] for row in rows if row['scope'] == 'choice-paint-output')
    results.append({'page': pages[index], 'paintedTranslated': sorted(set(source for scope, source, display in known)),
                    'factoryPageLabelsVerified': sorted(visible_page_labels),
                    'missingDictionary': sorted(set(source for scope, source, display in painted if not translation(source, scope)))})
    native.TDCH_SetEnabled(0)
    later(english_again)


def english_again():
    global index
    unchanged()
    restored = counts(records('restored'))
    for source in results[-1]['paintedTranslated']:
        assert any(restored.get((scope, source, source), 0) > before.get((scope, source, source), 0)
                   for scope in scopes), source
    index += 1
    if index < len(pages):
        factory.currentPage = pages[index]
        later(english)
        return
    assert any(row['paintedTranslated'] for row in results)
    for source in json.loads(os.environ.get('TDCH_TEST_EXPECT_FACTORY_TEXT', '[]')):
        assert any(source in row['factoryPageLabelsVerified'] or source in row['paintedTranslated']
                   for row in results), (source, results)
    (out / 'factory-palette-boundary.json').write_text(json.dumps({
        'asset': asset, 'pages': results, 'factoryTuplets': len(factory.customTuplets),
        'modelsAndPreferencesUnchanged': True, 'userOutputPixelsUnchanged': True,
        'lookalikeUserMenuExcluded': True}, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)


later(initialize, 45)
