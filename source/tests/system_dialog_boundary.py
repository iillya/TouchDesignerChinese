"""Check real system-dialog caption paint, models, English restore and outputs."""
import ctypes as C
import json, os, sys, traceback
from pathlib import Path
sys.dont_write_bytecode = True
out = Path(os.environ['TDCH_TEST_ROOT'])
repo = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
sys.path.insert(0,str(repo/'source/tools'))
from audit_dictionary import dictionary
translations = dictionary(repo/'translations/dictionary_zh.json')
native = C.CDLL(str(out.parent/'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [C.c_wchar_p,C.c_wchar_p]
native.TDCH_Error.restype = C.c_wchar_p
native.TDCH_WriteHelpText.argtypes = [C.c_wchar_p]
assert native.TDCH_Initialize(str(repo/'translations/dictionary_zh.json'),str(repo/'compatibility/native-ui-v1.sig')) == 11, native.TDCH_Error()
native.TDCH_SetEnabled(0)
method = os.environ.get('TDCH_TEST_UI_DIALOG','openWindowPlacement')
dialogs = {
 'openWindowPlacement':('dialog_winplacement',('Designer Mode Position on Startup','Get Current Window Position','Start in Perform Mode')),
 'openErrors':('dialog_error',('Refresh Errors','No Errors found.','Log Errors')),
 # Set Duration belongs to a collapsed range control in the initial dialog.
 # Require captions that are actually painted in the default visible view.
 'openExportMovie':('dialog_exportmovie',('Render Movie','Audio Codec','Movie FPS')),
 'openMIDIDeviceMapper':('dialog_mapper',('MIDI Console','Check MIDI Devices','Create New Mapping')),
}
name, expected = dialogs[method]
getattr(ui,method)()
root = op('/ui/dialogs/'+name)
assert root is not None
user = borrowed = None
baseline = models = preferences = counts = None
result = {'method':method,'path':root.path,'requiredCaptions':list(expected)}

def later(callback,frames=30):
    def guarded():
        try: callback()
        except BaseException:
            (out/'dialog-error.txt').write_text(traceback.format_exc(),'utf-8')
            C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1),2)
    run(guarded,delayFrames=frames)

def snapshot():
    values = {}
    for node in root.findChildren():
        if node.OPType == 'textCOMP':
            p = node.par.text
            values[node.path] = (str(p.mode),str(p.expr),str(p.eval()) if str(p.mode)=='ParMode.CONSTANT' else None)
    return values

def pixels(node):
    node.cook(force=True)
    image = node.numpyArray(delayed=False)
    assert image is not None and image.size and image[...,:3].max()>0
    return image.copy()

def records(name):
    path = out/(name+'.jsonl')
    native.TDCH_WriteHelpText(str(path))
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]

def count(rows,word,display):
    return sum(row['count'] for row in rows if row['scope']=='label-paint-system' and row['original']==word and row['display']==display)

def begin():
    global user,borrowed
    original = next(node for node in root.findChildren() if node.OPType=='textCOMP' and str(node.par.text.eval())==expected[0])
    label = op('/project1').create('textCOMP','user_caption')
    label.par.text = expected[0]
    label.par.w = 700
    label.par.h = 80
    label.openViewer()
    user = op('/project1').create('opviewerTOP','user_caption_output')
    user.par.opviewer = label.path
    borrowed = op('/project1').create('opviewerTOP','borrowed_system_caption_output')
    borrowed.par.opviewer = original.path
    later(warmup,60)

warmups = 0
def warmup():
    global warmups,baseline,models,preferences,counts
    images = [pixels(user),pixels(borrowed)]
    warmups += 1
    if warmups < 4:
        later(warmup,15); return
    baseline = images
    models = snapshot()
    preferences = {key:ui.preferences[key] for key in ui.preferences}
    rows = records('dialog-english')
    counts = {word:count(rows,word,word) for word in expected}
    assert all(counts.values()), counts
    native.TDCH_SetEnabled(1)
    later(chinese)

def unchanged():
    assert snapshot()==models
    assert preferences=={key:ui.preferences[key] for key in ui.preferences}
    assert (pixels(user)==baseline[0]).all()
    assert (pixels(borrowed)==baseline[1]).all()
    assert op('/project1/user_caption').par.text.eval()==expected[0]

def chinese():
    unchanged()
    rows = records('dialog-chinese')
    assert all(count(rows,word,translations[word]) for word in expected), expected
    native.TDCH_SetEnabled(0)
    later(english_again)

def english_again():
    unchanged()
    rows = records('dialog-english-again')
    assert all(count(rows,word,word)>counts[word] for word in expected)
    result.update({'captionsTranslatedAndRestored':True,'sourceModelsAndPreferencesUnchanged':True,
        'userAndBorrowedOutputPixelsUnchanged':True})
    (out/'system-dialog-boundary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
    C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1),0)

later(begin,60)
