"""Plugin provenance/entry validation and atomic publication, without loading it."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tempfile
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
checks = 0


def check(value):
    global checks
    checks += 1
    if not value:
        raise AssertionError(checks)


def rejects(callback, *args, **kwargs):
    try:
        callback(*args, **kwargs)
    except (ValueError, OSError):
        check(True)
    else:
        check(False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--classic-build', type=Path, required=True)
    parser.add_argument('--installer-manifest', type=Path)
    args = parser.parse_args()
    package = runpy.run_path(str(ROOT / 'source/inno/package.py'))
    plugin = runpy.run_path(str(ROOT / 'source/package_plugin.py'))
    with tempfile.TemporaryDirectory(prefix='TDChinese-plugin-package-check-') as temporary:
        root = Path(temporary)
        raw, archive, metadata = root / 'stage.zip', root / 'plugin.zip', root / 'manifest.json'
        raw.write_bytes(b'first complete artifact')
        publish = package['publish_release']
        publish(raw, archive, metadata, {'format': 'tdch-plugin-v1'}, path_field='archive')
        previous = (archive.read_bytes(), metadata.read_bytes())
        check(json.loads(previous[1])['archive'] == str(archive) and 'installer' not in json.loads(previous[1]))
        raw.write_bytes(b'new artifact')
        def fail(*args):
            raise OSError('simulated manifest publication failure')
        with patch.dict(publish.__globals__, {'publish_manifest': fail}):
            rejects(publish, raw, archive, metadata, {}, path_field='archive')
        check((archive.read_bytes(), metadata.read_bytes()) == previous)
        check(not list(root.glob('*.old-*')) and not list(root.glob('*.new-*')))
        rejects(publish, raw, archive, metadata, {}, path_field='unsupported')

        build, output = root / 'build', root / 'output'
        build.mkdir(); output.mkdir()
        for name in ('TDChinesePlugin.dll', 'TDChinese.dll', 'core-build-inputs.json', 'plugin-build-inputs.json', 'translations/dictionary_zh.json',
                     'compatibility/native-ui-v1.sig', 'compatibility/palette-ui-v1.templates'):
            target = build / name; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(args.build / name, target)  # Private mutation fixture; do not inherit source read-only flags.
        original = (build / 'TDChinesePlugin.dll').read_bytes()
        stamp = json.loads((build / 'plugin-build-inputs.json').read_text('utf-8'))
        dictionary = (build / 'translations/dictionary_zh.json').read_bytes()
        version = (ROOT / 'RELEASE_VERSION').read_text().strip()
        exe, info = output / f'TouchDesignerChinesePlugin{version}.zip', output / f'plugin-build{version}.json'
        exe.write_bytes(b'previous complete zip'); info.write_bytes(b'previous complete manifest')
        command = ['package_plugin', '--build', str(build), '--output', str(output)]
        def reject_package():
            with patch.object(sys, 'argv', command):
                rejects(plugin['main'])
            check(exe.read_bytes() == b'previous complete zip' and info.read_bytes() == b'previous complete manifest')
        changed = dict(stamp, schema='wrong-adapter-format')
        (build / 'plugin-build-inputs.json').write_text(json.dumps(changed), 'utf-8')
        reject_package()
        (build / 'plugin-build-inputs.json').write_text(json.dumps(stamp), 'utf-8')
        (build / 'TDChinesePlugin.dll').write_bytes(b'changed since compilation')
        reject_package()
        classic = (args.classic_build / 'TDChinese.dll').read_bytes()
        (build / 'TDChinesePlugin.dll').write_bytes(classic)
        changed = dict(stamp, librarySHA256=hashlib.sha256(classic).hexdigest())
        (build / 'plugin-build-inputs.json').write_text(json.dumps(changed), 'utf-8')
        reject_package()  # A renamed starter DLL has no official plugin entry.
        (build / 'TDChinesePlugin.dll').write_bytes(original)
        (build / 'plugin-build-inputs.json').write_text(json.dumps(stamp), 'utf-8')
        (build / 'translations/dictionary_zh.json').write_bytes(b'{}')
        reject_package()
        (build / 'translations/dictionary_zh.json').write_bytes(dictionary)
        core_bytes = (build / 'TDChinese.dll').read_bytes()
        (build / 'TDChinese.dll').write_bytes(b'changed core')
        reject_package()
        (build / 'TDChinese.dll').write_bytes(core_bytes)
        core = package['shared_core']
        read_version = package['binary_version']

        def replace_during_validation(path):
            version = read_version(path)
            # An overlay changes the DLL hash without changing its PE version or exports.
            path.write_bytes(core_bytes + b'changed after the first digest')
            return version

        with patch.dict(core.__globals__, {'binary_version': replace_during_validation}):
            rejects(core, build)
        (build / 'TDChinese.dll').write_bytes(core_bytes)
        core_stamp_path = build / 'core-build-inputs.json'
        core_stamp = core_stamp_path.read_bytes()
        core_stamp_path.write_text('{}', 'utf-8')
        reject_package()
        core_stamp_path.write_bytes(core_stamp)
        probe_stamp = json.loads(core_stamp)
        probe_stamp['fontPixelProbe'] = True
        core_stamp_path.write_text(json.dumps(probe_stamp), 'utf-8')
        reject_package()
        probe_stamp.pop('fontPixelProbe')
        core_stamp_path.write_text(json.dumps(probe_stamp), 'utf-8')
        reject_package()
        core_stamp_path.write_bytes(core_stamp)
        with patch.object(sys, 'argv', command):
            plugin['main']()
        manifest = json.loads(info.read_text('utf-8'))
        check(manifest['format'] == 'tdch-plugin-v1' and manifest['version'] == (ROOT / 'RELEASE_VERSION').read_text().strip())
        check(manifest['sha256'] == hashlib.sha256(exe.read_bytes()).hexdigest())
        with zipfile.ZipFile(exe) as zipped:
            check(zipped.testzip() is None and len(zipped.namelist()) == 11)
            check(all(name.startswith('TouchDesignerChinese/') and not name.endswith('.exe') for name in zipped.namelist()))
            check(all(hashlib.sha256(zipped.read('TouchDesignerChinese/' + e['name'])).hexdigest() == e['sha256'] for e in manifest['files']))
        check(manifest['sharedCore']['sha256'] == hashlib.sha256((args.classic_build / 'TDChinese.dll').read_bytes()).hexdigest())
        if args.installer_manifest:
            installer = json.loads(args.installer_manifest.read_text('utf-8'))
            check(installer['sharedCore'] == manifest['sharedCore'])
    print(f'{checks} plugin packaging/publication checks passed; no plugin code executed')


if __name__ == '__main__':
    main()
