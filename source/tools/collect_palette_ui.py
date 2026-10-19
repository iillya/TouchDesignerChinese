"""Collect shipped Palette component UI in an isolated, non-cooking network.

Run through tests/run_host.py. Collection files stay in TDCH_TEST_ROOT.
"""
import ctypes
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
palette = Path(app.installFolder) / 'Samples/Palette'
paths = sorted(palette.rglob('*.tox'))
selection = os.environ.get('TDCH_TEST_PALETTE_FILES')
if selection:
    paths = [palette / value for value in json.loads(selection)]
assert paths and all(path.is_file() and path.resolve().is_relative_to(palette.resolve()) for path in paths)
network = op('/project1').create('baseCOMP', 'palette_collection')
network.allowCooking = False
records, errors = [], []
position = 0


def write(name, value):
    (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf-8')


def step():
    global position
    try:
        if position == len(paths):
            write('palette-display-metadata.json', {'catalogCount': len(paths), 'components': records, 'errors': errors})
            ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if not errors else 3)
            return
        path = paths[position]
        position += 1
        node = network.loadTox(path.as_posix())
        # Host initialization can defer imported content. Collect after it has
        # had several frames, with the collection network still unable to cook.
        run(lambda path=path, node=node: collect(path, node), delayFrames=5)
    except Exception:
        errors.append({'asset': path.relative_to(palette).as_posix(), 'error': traceback.format_exc()})
        run(step, delayFrames=1)


def collect(path, node):
    try:
        # Shipped assets commonly wrap the actual named component together with
        # help/icon operators. Collect that component's UI, retaining the wrapper
        # solely as the disposable load owner.
        wrapper = node
        content = wrapper.op(path.stem)
        if content is not None and content.isCOMP:
            node = content
        parameters = []
        for par in node.customPars:
            record = {'name': par.name, 'label': par.label, 'page': par.page.name if par.page else '',
                      'style': par.style, 'hidden': par.hidden, 'help': par.help}
            if par.isMenu:
                record['menuSource'] = par.menuSource
                if not par.menuSource:
                    record['menuNames'] = list(par.menuNames or [])
                    record['menuLabels'] = list(par.menuLabels or [])
            parameters.append(record)
        records.append({'asset': path.relative_to(palette).as_posix(), 'name': node.name,
                        'type': node.OPType, 'parameters': parameters,
                        'tags': sorted(node.tags), 'storageKeys': sorted(node.storage),
                        'externalTox': {'value': str(node.par.externaltox.val), 'expression': node.par.externaltox.expr},
                        'customPages': [page.name for page in node.customPages],
                        'tuplets': [[tuplet[0].tupletName, tuplet[0].label] for tuplet in node.customTuplets],
                        'children': len(node.children),
                        'childComponents': [{'name': child.name, 'type': child.OPType,
                                             'customParameterCount': len(child.customPars)}
                                            for child in node.children if child.isCOMP]})
    except Exception:
        errors.append({'asset': path.relative_to(palette).as_posix(), 'error': traceback.format_exc()})
    finally:
        if wrapper is not None and wrapper.valid:
            wrapper.destroy()
        write('collection-progress.json', {'processed': position, 'total': len(paths),
                                           'collected': len(records), 'errors': len(errors)})
        run(step, delayFrames=1)


run(step, delayFrames=1)
