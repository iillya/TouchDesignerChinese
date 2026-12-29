"""Standalone regression checks for resource validation and test-tool ownership."""
import json
import runpy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source/tools'))
from audit_dictionary import dictionary, dictionary_bytes
from build_palette_templates import canonical
from run_display_catalog import digest, freeze_source, inventory_lock, parallel_inventory, read_report, require
from run_host import make_project
from workspace_hygiene import external_output, inspect_workspace

checks = 0


def check(value):
    global checks
    checks += 1
    if not value:
        raise AssertionError(f'Maintenance check {checks}')


def rejects(function, *args):
    try:
        function(*args)
    except (ValueError, OSError):
        check(True)
    else:
        check(False)


with tempfile.TemporaryDirectory(prefix='TouchDesignerChinese-maintenance-') as temporary:
    directory = Path(temporary)
    rejects(external_output, ROOT / 'audit.json')
    check(external_output(directory / 'report.json') == directory.resolve() / 'report.json')
    clean_fixture = directory / 'clean-workspace'
    (clean_fixture / 'source/tests').mkdir(parents=True)
    (clean_fixture / 'RELEASE_VERSION').write_text('1.0.2', 'utf-8')
    (clean_fixture / 'source/tests/regression.py').write_text('# source is retained', 'utf-8')
    check(inspect_workspace(clean_fixture) == [])
    (clean_fixture / 'source/tests/__pycache__').mkdir()
    (clean_fixture / 'source/tests/__pycache__/regression.pyc').write_bytes(b'cache')
    check(any('__pycache__' in finding for finding in inspect_workspace(clean_fixture)))
    (clean_fixture / 'build').mkdir()
    check(any('build:' in finding for finding in inspect_workspace(clean_fixture)))
    (clean_fixture / 'source/test.log').write_text('generated', 'utf-8')
    check(any('test.log:' in finding for finding in inspect_workspace(clean_fixture)))
    (clean_fixture / 'source/fixture.toe.dir').mkdir()
    check(any('fixture.toe.dir:' in finding for finding in inspect_workspace(clean_fixture)))
    dist = clean_fixture / 'dist'
    dist.mkdir()
    package = dist / 'TouchDesignerChineseInstaller1.0.2.exe'
    package.write_bytes(b'fixture')
    check(any('unverified package receipt' in finding for finding in inspect_workspace(clean_fixture)))
    receipt = dist / 'installer-build1.0.2.json'
    receipt.write_text(json.dumps({'version': '1.0.2', 'sha256': digest(package),
                                   'sharedCore': {'abi': 1}}), 'utf-8')
    check(not any(finding.startswith('dist/') for finding in inspect_workspace(clean_fixture)))
    package.write_bytes(b'modified fixture')
    (dist / 'old-package.zip').write_bytes(b'old archive')
    check(any('unverified package receipt' in finding for finding in inspect_workspace(clean_fixture)))
    check(any('old-package.zip: unexpected deliverable' in finding for finding in inspect_workspace(clean_fixture)))
    # Native menu panels can exist before their definition DAT has its rows.
    # Simulate only the SDK metadata needed by preflight, never create a panel.
    class MenuDefinition:
        def __init__(self, values): self.values = values
        def __getitem__(self, key): return self.values.get(key)
    deferred, readiness = [], []
    bar = object()
    parent = SimpleNamespace(op=lambda _: None, create=lambda *_: (_ for _ in ()).throw(AssertionError('Unexpected panel creation')))
    definition = MenuDefinition({})
    menu = SimpleNamespace(op=lambda _: definition, panelParent=lambda: bar, parent=lambda: parent)
    def lookup(path):
        return bar if path.endswith('emptypanel') else menu
    lookup.TDResources = object()
    def schedule(callback, *, delayFrames, delayRef):
        assert delayFrames > 0 and delayRef is lookup.TDResources
        deferred.append(callback)
    sdk = SimpleNamespace(op=lookup, run=schedule)
    namespace = {'__name__': 'tdch_menu_preflight_fixture'}
    with patch.dict(sys.modules, {'td': sdk}):
        exec(compile((ROOT / 'source/native/menu_control.py').read_text('utf-8'), 'menu_control.py', 'exec'), namespace)
    namespace['_native'] = SimpleNamespace(TDCH_MenuReady=lambda value: readiness.append(value), TDCH_MenuWidth=lambda *_: 0)
    namespace['install']()
    check(len(deferred) == 1 and not readiness)
    definition.values[('button4', 1)] = SimpleNamespace(val='Help')
    namespace['install']()
    check(len(deferred) == 2 and not readiness)
    definition.values[('font_size', 1)] = 9.0
    with patch('pathlib.Path.is_file', return_value=True):
        namespace['install']()
    check(readiness == [0] and len(deferred) == 2)
    definition.values.clear(); namespace['_attempts'] = 119
    namespace['install']()
    check(len(deferred) == 2 and namespace['_attempts'] == 120)
    native = SimpleNamespace(TDCH_MenuWidth=lambda *_: 20, TDCH_MenuReady=lambda *_: None,
                             TDCH_MenuLayoutResult=lambda *_: None, TDCH_MenuActivate=lambda *_: None,
                             TDCH_SdkInitialize=lambda: 1, TDCH_PollControls=lambda: None)
    with patch('ctypes.PyDLL', return_value=native) as bind:
        namespace['attach']('TDChinese.dll', 1)
        bind.assert_called_once_with('TDChinese.dll', handle=1)
    check(len(deferred) == 3 and namespace['_attempts'] == 120 and namespace['_native'] == native)
    # A pending request still gets its SDK poll when the owned menu was removed
    # between frames. Readiness is then cleared without touching another node.
    missing_menu_events = []
    sdk.op = lambda _: None
    native.TDCH_PollControls = lambda: missing_menu_events.append('poll')
    native.TDCH_MenuReady = lambda value: missing_menu_events.append(('ready', value))
    namespace['update_hover']()
    check(missing_menu_events == ['poll', ('ready', 0)])
    source = directory / 'dictionary.json'
    def fixture(entries):
        source.write_text(json.dumps({'$schema': 'sp-translation-v1',
            'language': 'zh-CN', 'translations': entries}, ensure_ascii=False), 'utf-8')
    for prefix in ('@tdch-palette-v1:@tdch-factory-text-v1:',
                   '@tdch-palette-v1:@tdch-node-v1:', '@tdch-unknown-v0:'):
        fixture({prefix + 'Field': '字段'})
        rejects(dictionary, source)
    fixture({'@tdch-factory-text-v1:Field': '字段'})
    check(dictionary(source) == {'@tdch-factory-text-v1:Field': '字段'})
    fixture({'literal\u2028separator': '中文\u2028文本'})
    check(dictionary(source) == {'literal\u2028separator': '中文\u2028文本'})
    fixture({'line\nnext\tcell': '多行\n文本\t单元'})
    check(dictionary(source) == {'line\nnext\tcell': '多行\n文本\t单元'})
    fixture({'x' * 4097: '中文'})
    rejects(dictionary, source)
    fixture({f'key{i}': '中文' for i in range(65537)})
    rejects(dictionary, source)
    for extra in ({'note': '\ud800'}, {'\ud800': 'metadata'}):
        document = {'$schema': 'sp-translation-v1', 'language': 'zh-CN',
                    'translations': {'File': '文件'}, **extra}
        rejects(dictionary_bytes, json.dumps(document).encode('utf-8'))
    metadata = 0
    for _ in range(64):
        metadata = [metadata]
    document = {'$schema': 'sp-translation-v1', 'language': 'zh-CN',
                'translations': {'File': '文件'}, 'note': metadata}
    check(dictionary_bytes(json.dumps(document).encode()) == {'File': '文件'})
    document['note'] = [metadata]
    rejects(dictionary_bytes, json.dumps(document).encode())
    long_number = b'9' * 5000
    document = b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"File":"file"},"note":' + long_number + b'}'
    check(dictionary_bytes(document) == {'File': 'file'})
    rejects(dictionary_bytes, b'{"$schema":"sp-translation-v1","language":"zh-CN","translations":{"File":' + long_number + b'}}')
    # Restore invalid metadata for the packaging rejection fixture below.
    document = {'$schema': 'sp-translation-v1', 'language': 'zh-CN',
                'translations': {'File': '文件'}, 'note': [metadata]}
    # Validate the exact staged snapshot before starting the installer compiler.
    # A copied invalid dictionary must never become a hash-correct broken package.
    build = directory / 'invalid-package-build'
    (build / 'translations').mkdir(parents=True)
    (build / 'compatibility').mkdir()
    for name in ('TDChinese.dll', 'TDChineseLauncher.exe', 'installer-support.dll',
                 'compatibility/native-ui-v1.sig', 'compatibility/palette-ui-v1.templates'):
        (build / name).write_bytes(b'private unexecuted fixture')
    (build / 'translations/dictionary_zh.json').write_text(json.dumps(document), 'utf-8')
    compiler = directory / 'NeverExecutedISCC.exe'
    compiler.write_bytes(b'private unexecuted fixture')
    destination = directory / 'existing-release'
    destination.mkdir()
    previous_exe = destination / 'TouchDesignerChineseInstaller.exe'
    previous_manifest = destination / 'package-build.json'
    previous_exe.write_bytes(b'previous complete installer')
    previous_manifest.write_bytes(b'previous complete manifest')
    package = runpy.run_path(str(ROOT / 'source/inno/package.py'))
    command = ['package', '--build', str(build), '--output', str(destination), '--iscc', str(compiler)]
    def fixture_binary_hashes(folder):
        return {name: digest(folder / name) for name in ('TDChineseLauncher.exe', 'installer-support.dll')}
    with patch.object(sys, 'argv', command), patch('subprocess.run') as compile_installer, \
            patch.dict(package['main'].__globals__, {'shared_core': lambda _: {'abi': 1},
                                                     'installer_binary_hashes': fixture_binary_hashes}):
        rejects(package['main'])
        check(not compile_installer.called)
    check(previous_exe.read_bytes() == b'previous complete installer' and
          previous_manifest.read_bytes() == b'previous complete manifest')
    # A valid dictionary cannot make an old executable a new release. Verify
    # versions on the frozen staged files, before invoking the compiler.
    (build / 'translations/dictionary_zh.json').write_text(json.dumps({
        '$schema': 'sp-translation-v1', 'language': 'zh-CN', 'translations': {'File': '文件'}}), 'utf-8')
    checked_versions = []
    expected = tuple(map(int, package['VERSION'].split('.'))) + (0,)
    def staged_version(path):
        checked_versions.append(path)
        return (0, 0, 0, 0) if path.name == 'TDChineseLauncher.exe' else expected
    with patch.object(sys, 'argv', command), patch('subprocess.run') as compile_installer, \
            patch.dict(package['main'].__globals__, {'binary_version': staged_version,
                                                     'shared_core': lambda _: {'abi': 1},
                                                     'installer_binary_hashes': fixture_binary_hashes}):
        rejects(package['main'])
        check(not compile_installer.called)
    check(len(checked_versions) == 2 and all(p.parent != build for p in checked_versions))
    check(previous_exe.read_bytes() == b'previous complete installer' and
          previous_manifest.read_bytes() == b'previous complete manifest')
    shipped = dictionary(ROOT / 'translations/dictionary_zh.json')
    # Test the reviewed context distinction, not a dictionary size that
    # becomes obsolete whenever legitimate UI omissions are filled.
    check(shipped['Shuffle'] == '采样重组' and
          shipped['@tdch-builtin-label-v1:Shuffle|Shuffle'] == '摇摆节奏' and
          shipped['@tdch-builtin-label-v1:Clip|Clip'] == '片段')
    check(shipped['Top'] == '上' and shipped['TOP'] == 'TOP' and
          shipped['Notch'] == 'Notch' and shipped['@tdch-op-caption-v1:Notch'] == 'Notch' and
          shipped['@tdch-op-caption-v1:Level'] == '色阶')
    check(shipped['Root'] == '根' and shipped['Square'] == '方形' and
          shipped['@tdch-menu-v1:preop|Root'] == '平方根' and
          shipped['@tdch-menu-v1:preop|Square'] == '平方' and
          shipped['@tdch-menu-v1:wavetype|Square'] == '方波')
    check(shipped['@tdch-menu-v1:format|Mono'] == '单声道' and
          shipped['@tdch-menu-v1:Imagecolor|Mono'] == '单色')
    for tuples in ([], [('A', 'B'), ('A', 'C')], [('A' * 1025, 'B')], [('A', 'B' * 4097)]):
        rejects(canonical, tuples)
    check(canonical([('B', '中文'), ('A', '')]) == b'1:A0:1:B6:' + '中文'.encode('utf-8'))
    source.write_text('frozen', 'utf-8')
    frozen = freeze_source(source, directory / 'frozen')
    check(frozen.read_text('utf-8') == 'frozen')
    source.write_text('changed', 'utf-8')
    rejects(freeze_source, source, directory / 'frozen')
    rejects(require, False, 'Ownership check remains active with Python -O')
    lock = directory / 'inventory.lock'
    with inventory_lock(lock):
        rejects(lambda: inventory_lock(lock).__enter__())
    with inventory_lock(lock):
        check(True)
    report = directory / 'report.json'
    task, hashes, inputs = {'items': ['A']}, {'dll': 'hash'}, {'collectorSHA256': 'collector'}
    valid = {'finished': True, 'errors': [], 'inputHashes': hashes,
             'collectorSHA256': 'collector', 'components': [{'type': 'A'}]}
    report.write_text(json.dumps(valid), 'utf-8')
    check(read_report(report, 0, task, hashes, inputs)[0])
    valid['components'].append({'type': 'A'})
    report.write_text(json.dumps(valid), 'utf-8')
    check(not read_report(report, 0, task, hashes, inputs)[0])
    report.write_text('{unfinished', 'utf-8')
    check(read_report(report, 0, task, hashes, inputs) == (False, None))
    rejects(make_project, directory, ROOT / 'generated', Path(__file__))
    with patch('run_host.__file__', str(directory / 'frozen/run_host.py')):
        rejects(make_project, directory, ROOT / 'generated', Path(__file__))
    installation = directory / 'installation'
    sample = installation / 'Samples/Setup/Base/NewProject.toe'
    sample.parent.mkdir(parents=True)
    sample.write_bytes(b'x' * 800)

    def utility(command, **kwargs):
        project = Path(command[1])
        if command[0].endswith('toeexpand.exe'):
            expanded = project.with_suffix('.toe.dir')
            expanded.mkdir()
            (expanded / 'project1.n').write_text('owned fixture', 'utf-8')
            project.with_suffix('.toe.toc').write_text('project1.n\n', 'utf-8')
            return SimpleNamespace(returncode=1, stdout=b'expanded')
        return SimpleNamespace(returncode=0, stdout=b'collapsed')

    with patch('run_host.subprocess.run', utility), patch('run_host.__file__', str(directory / 'frozen/run_host.py')):
        generated = make_project(installation, directory / 'generated', Path(__file__))
        check(generated.is_file())
        rejects(make_project, installation, directory / 'generated', Path(__file__))

    # The shared coordinator must also execute a one-worker run, retry a failed
    # batch individually and verify reports before advancing the checkpoint.
    collector = directory / 'collector.py'
    runner = directory / 'runner.py'
    resource = directory / 'resource'
    for path in (collector, runner, resource):
        path.write_text('frozen', 'utf-8')
    hashes = {'resource': digest(resource)}
    inputs = {'collectorSHA256': digest(collector), 'runnerSHA256': digest(runner)}
    state = {'tasks': [{'kind': 'builtin', 'family': 'TOP', 'items': ['A', 'B']}],
             'results': [], 'attempts': [], 'errors': []}
    args = SimpleNamespace(workers=1, name='one-worker', recover_stopped=False,
                           installation=directory, timeout=30)

    def collect(command, **kwargs):
        session = Path(command[command.index('--root') + 1])
        session.mkdir()
        selected = json.loads(kwargs['env']['TDCH_TEST_DISPLAY_ITEMS'])
        successful = len(selected) == 1
        data = {'finished': successful, 'errors': [], 'inputHashes': hashes,
                'collectorSHA256': inputs['collectorSHA256'],
                'components': [{'type': item} for item in selected]}
        (session / 'parameter-display-catalog.json').write_text(json.dumps(data), 'utf-8')
        return SimpleNamespace(returncode=0 if successful else 1, stdout=b'owned fixture')

    with patch('run_display_catalog.subprocess.run', collect):
        code = parallel_inventory(args, directory, directory / 'journal.json', state,
                                  collector, runner, hashes, ['resource'], inputs, ['A', 'B'])
    check(code == 0 and state['completedCount'] == 2 and len(state['attempts']) == 3)
    check(not state['runningTasks'] and not state['tasks'] and not state['errors'])
    (directory / 'one-worker.stop').write_text('', 'utf-8')
    state['tasks'].append({'kind': 'builtin', 'family': 'TOP', 'items': ['C']})
    check(parallel_inventory(args, directory, directory / 'journal.json', state,
                             collector, runner, hashes, ['resource'], inputs, ['C']) == 4)
    check(state['status'] == 'stopped' and len(state['tasks']) == 1)

print(f'{checks} maintenance checks passed')
