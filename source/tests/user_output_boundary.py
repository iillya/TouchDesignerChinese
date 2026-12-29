"""Compare rendered user content with localization enabled and disabled."""
import ctypes
import hashlib
import json
import os
from pathlib import Path

out = Path(os.environ['TDCH_TEST_ROOT'])
repository = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[2]
resources = Path(os.environ.get('TDCH_TEST_RESOURCE_ROOT', str(out.parent)))
native = ctypes.CDLL(str(resources / 'TDChinese.dll'))
native.TDCH_Initialize.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
native.TDCH_Error.restype = ctypes.c_wchar_p
native.TDCH_WriteStacks.argtypes = [ctypes.c_wchar_p]
native.TDCH_ExcludedCount.restype = ctypes.c_uint64
if not native.TDCH_Initialize(str(repository / 'translations/dictionary_zh.json'),
                              str(repository / 'compatibility/native-ui-v1.sig')):
    raise RuntimeError(native.TDCH_Error())
button = op('/project1').create('buttonCOMP', 'user_button')
user_button_label = os.environ.get('TDCH_TEST_USER_BUTTON_LABEL', 'File')
button.par.label = user_button_label
viewer = op('/project1').create('opviewerTOP', 'user_panel_output')
viewer.par.opviewer = button.path
texttop = op('/project1').create('textTOP', 'user_text_output')
texttop.par.text = 'File Edit Save'
constant = op('/project1').create('constantCHOP', 'user_constant')
parameter = op('/project1').create('parameterCOMP', 'user_parameter_panel')
parameter.par.op = constant.path
parameter_viewer = op('/project1').create('opviewerTOP', 'user_parameter_output')
parameter_viewer.par.opviewer = parameter.path
outputs = (viewer, texttop, parameter_viewer)
native.TDCH_SetEnabled(0)
before = {}
result = {}
warmup_count = 0


def image(node):
    node.cook(force=True)
    pixels = node.numpyArray(delayed=False)
    if pixels is None or pixels.size == 0:
        raise RuntimeError('No rendered user output: ' + node.path)
    return pixels.copy()


def capture_english():
    for node in outputs:
        before[node.name] = image(node)
        node.save(str(out / (node.name + '-english.png')))
    native.TDCH_SetEnabled(1)
    run(capture_chinese, delayFrames=30)


def capture_chinese():
    for node in outputs:
        pixels = image(node)
        result[node.name] = {'pixelsUnchanged': bool((pixels == before[node.name]).all()),
                            'shape': list(pixels.shape),
                            'hash': hashlib.sha256(pixels.tobytes()).hexdigest(),
                            'hasVisibleContent': bool(pixels[..., :3].max() > 0)}
        node.save(str(out / (node.name + '-chinese.png')))
    result['parameterValuesUnchanged'] = button.par.label.eval() == user_button_label and texttop.par.text.eval() == 'File Edit Save'
    result['outputDisplayCallsExcluded'] = native.TDCH_ExcludedCount()
    native.TDCH_WriteStacks(str(out / 'output-stacks.tsv'))
    (out / 'user-output-boundary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    passed = result['parameterValuesUnchanged'] and all(result[n.name]['pixelsUnchanged'] and
        result[n.name]['hasVisibleContent'] for n in outputs)
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if passed else 3)


def warmup():
    global warmup_count
    for node in outputs:
        image(node)
    warmup_count += 1
    run(warmup if warmup_count < 4 else capture_english, delayFrames=15)


run(warmup, delayFrames=30)
