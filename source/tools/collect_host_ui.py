"""Collect built-in display metadata inside an isolated disposable host project.

Use source/tests/run_host.py. Results stay in TDCH_TEST_ROOT; parameter names,
menu keys and user values are recorded separately from display text. No parameter
is evaluated and the temporary collection network is not allowed to cook.
"""
import ctypes
import json
import os
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
if Path(project.folder).resolve() != out:
    raise RuntimeError('Collection requires the disposable test project')

network = op('/project1').create('baseCOMP', 'tdch_metadata_collection')
network.allowCooking = False
catalog = [(family, kind) for family, kinds in sorted(families.items()) for kind in kinds]
records = []
errors = []
position = 0


def kind_name(kind):
    return getattr(kind, '__name__', str(kind))


def write(name, value):
    (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf-8')


write('operator-catalog.json', [{'family': family, 'type': kind_name(kind)} for family, kind in catalog])


def step():
    global position
    try:
        for unused in range(8):
            if position == len(catalog):
                finish()
                return
            family, kind = catalog[position]
            position += 1
            node = None
            try:
                node = network.create(kind, 'metadata_item')
                parameters = []
                for par in node.pars():
                    if par.isCustom:
                        continue
                    record = {'name': par.name, 'label': par.label, 'page': par.page.name if par.page else '',
                              'style': par.style, 'hidden': par.hidden, 'help': par.help}
                    if par.isMenu:
                        record['menuSource'] = par.menuSource
                        if not par.menuSource:
                            record['menuNames'] = list(par.menuNames or [])
                            record['menuLabels'] = list(par.menuLabels or [])
                    parameters.append(record)
                records.append({'family': family, 'type': kind_name(kind), 'parameters': parameters})
            except Exception:
                errors.append({'family': family, 'type': kind_name(kind), 'error': traceback.format_exc()})
            finally:
                if node is not None and node.valid:
                    node.destroy()
        write('collection-progress.json', {'processed': position, 'total': len(catalog),
                                           'collected': len(records), 'errors': len(errors)})
        run(step, delayFrames=1)
    except BaseException:
        write('collection-fatal.json', {'error': traceback.format_exc()})
        ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 2)


def finish():
    write('host-display-metadata.json', {'catalogCount': len(catalog), 'operators': records, 'errors': errors})
    # Inventory the host's UI components without modifying any of them.
    ui_root = op('/ui')
    if ui_root:
        write('host-ui-roots.json', [{'path': child.path, 'type': child.type}
                                    for child in ui_root.findChildren(depth=2)])
    ctypes.WinDLL('kernel32').TerminateProcess(ctypes.c_void_p(-1), 0 if records else 3)


run(step, delayFrames=1)
