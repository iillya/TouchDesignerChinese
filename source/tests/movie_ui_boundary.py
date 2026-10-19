"""Exercise parameter captions/choices and referenced parameter output.

TDCH_TEST_PARAMETER_TYPE selects moviefileinTOP (default) or noiseTOP.
"""
import ctypes as C
import json, os, traceback
from pathlib import Path
import sys

out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(repo / 'source/tools'))
from audit_dictionary import dictionary
translations = dictionary(repo / 'translations/dictionary_zh.json')
native = C.CDLL(str(out.parent / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p, C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(repo / 'translations/dictionary_zh.json'), str(repo / 'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
kind = os.environ.get('TDCH_TEST_PARAMETER_TYPE', 'moviefileinTOP')
cases = {
    'moviefileinTOP': ('Image', ('Bottom Half is Alpha (AAA)', 'HLG Peak Nits',
                              'Loading/Error Image', 'Decode Pixel Format')),
    'noiseTOP': ('Noise', ('Harmonic Gain', 'Simplex 3D (GPU)')),
}
page, expected = cases[kind]
movie = op('/project1').create(kind, 'parameter_fixture')
movie.currentPage = page
movie.openParameters()
assert all(word in translations for word in expected)
panel = op('/project1').create('parameterCOMP', 'referenced_user_parameters')
panel.par.op = movie.path
panel.par.w = 700
panel.par.h = 700
output = op('/project1').create('opviewerTOP', 'user_output')
output.par.opviewer = panel.path
preferences = {key: ui.preferences[key] for key in ui.preferences}

def snapshot():
    # The default Index expression evaluates me.time.frame. Compare its stored
    # expression/mode; constant parameters additionally retain evaluated values.
    return [(p.name, p.label, str(p.expr), str(p.mode),
             str(p.eval()) if str(p.mode) == 'ParMode.CONSTANT' else None,
             list(p.menuNames or []), list(p.menuLabels or [])) for p in movie.pars()]

models = snapshot()
baseline = None
counts = None
warmups = 0
result = {'operator': movie.type, 'page': str(movie.currentPage), 'sources': list(expected)}

def later(callback, frames=30):
    def guarded():
        try:
            callback()
        except BaseException:
            (out / 'movie-ui-error.txt').write_text(traceback.format_exc(), 'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)
    run(guarded, delayFrames=frames)

def pixels():
    output.cook(force=True)
    image = output.numpyArray(delayed=False)
    assert image is not None and image.size and image[..., :3].max() > 0
    return image.copy()

def records(name):
    path = out / (name + '.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]

def count(rows, word, display):
    return sum(row['count'] for row in rows
               if row['scope'] in ('ui-getter', 'choice-paint-system')
               and row['original'] == word and row['display'] == display)

def warmup():
    global warmups
    pixels()
    warmups += 1
    later(warmup if warmups < 4 else english, 15)

def english():
    global baseline, counts
    baseline = pixels()
    rows = records('movie-ui-english')
    counts = {word: count(rows, word, word) for word in expected}
    assert all(counts.values()), counts
    native.TDCH_SetEnabled(1)
    later(chinese)

def unchanged():
    assert snapshot() == models
    assert preferences == {key: ui.preferences[key] for key in ui.preferences}
    assert (pixels() == baseline).all()

def chinese():
    unchanged()
    rows = records('movie-ui-chinese')
    missing = [word for word in expected if not count(rows, word, translations[word])]
    assert not missing, missing
    native.TDCH_SetEnabled(0)
    later(english_again)

def english_again():
    unchanged()
    rows = records('movie-ui-english-again')
    assert all(count(rows, word, word) > counts[word] for word in expected)
    result.update({'captionsTranslatedAndRestored': True, 'modelsAndMenuKeysUnchanged': True,
                   'referencedUserOutputPixelsUnchanged': True, 'preferencesUnchanged': True})
    (out / 'movie-ui-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 0)

later(warmup, 60)
