"""Build a separate plugin ZIP; never replace the starter installer."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
sys.path.insert(0, str(ROOT / 'source/tools'))
from package_common import VERSION, CORE_FILES, shared_core, binary_version, publish_release, digest, payload_bytes, stage_installation_guide
from audit_dictionary import dictionary_bytes, MAX_DICTIONARY_BYTES
from inspect_host import PE

ARCHIVE_NAME = f'TouchDesignerChinesePlugin{VERSION}.zip'
MANIFEST_NAME = f'plugin-build{VERSION}.json'


def inputs():
    names = ('native/plugin_entry.cpp', 'native/plugin_api.h', 'native/launch_protocol.h', 'version.h', 'build.ps1')
    return {'source/' + name: digest(ROOT / 'source' / name) for name in names}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build, output = args.build.resolve(), args.output.resolve()
    if output == ROOT or ROOT in output.parents:
        parser.error('Stage outside the project, then publish the verified archive separately')
    core = shared_core(build)
    stamp = json.loads((build / 'plugin-build-inputs.json').read_text('utf-8'))
    if (stamp.get('schema') != 'tdch-adapter-build-v1' or stamp.get('coreSHA256') != core['sha256'] or
            stamp.get('library') != 'TDChinesePlugin.dll' or stamp.get('inputs') != inputs() or
            stamp.get('librarySHA256') != digest(build / 'TDChinesePlugin.dll')):
        raise ValueError('Plugin build is stale or not produced by build.ps1 -Plugin')
    version = VERSION
    payload = {name: build / name for name in CORE_FILES}
    payload.update({'TDChinesePlugin.dll': build / 'TDChinesePlugin.dll',
               'touchdesigner.ico': ROOT / 'icon/touchdesigner.ico',
               'README.md': ROOT / 'PLUGIN.md', 'LICENSE': ROOT / 'LICENSE',
               'THIRD_PARTY_LICENSES.txt': ROOT / 'third_party/zydis/LICENSE'})
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='TDChinese-plugin-') as temporary:
        stage = Path(temporary)
        folder = stage / 'TouchDesignerChinese'
        entries = []
        for name, source in payload.items():
            if not source.is_file() or source.is_symlink():
                raise ValueError('Missing or linked payload: ' + str(source))
            data = payload_bytes(name, source, core)
            if name == 'TDChinesePlugin.dll' and hashlib.sha256(data).hexdigest() != stamp['librarySHA256']:
                raise ValueError('Adapter changed during packaging')
            if name == 'translations/dictionary_zh.json':
                if len(data) > MAX_DICTIONARY_BYTES:
                    raise ValueError('Oversized dictionary')
                dictionary_bytes(data, str(source))
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            entries.append({'name': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        stage_installation_guide(folder, entries)
        dll = folder / 'TDChinesePlugin.dll'
        if binary_version(dll) != tuple(map(int, version.split('.'))) + (0,):
            raise ValueError('Plugin binary version mismatch')
        pe = PE(dll)
        required = {'FillDATPluginInfo', 'CreateDATInstance', 'DestroyDATInstance',
                    'TDCH_PluginState', 'TDCH_PluginError'}
        if pe.machine != 0x8664 or not required <= {e['name'] for e in pe.exports()}:
            raise ValueError('The payload is not an x64 Custom DAT localization plugin')
        manifest = {'format': 'tdch-plugin-v1', 'version': version, 'platform': 'windows-x64',
                    'entry': 'TDChinesePlugin.dll', 'sharedCore': core, 'loader': 'Custom DAT registration',
                    'operatorInstanceRequired': False, 'files': entries, 'sdkHeaders': stamp['sdkHeaders']}
        (folder / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), 'utf-8')
        archive = stage / ARCHIVE_NAME
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
            for path in sorted(folder.rglob('*')):
                if path.is_file():
                    zipped.write(path, path.relative_to(stage).as_posix())
        with zipfile.ZipFile(archive) as zipped:
            if zipped.testzip() is not None:
                raise ValueError('Archive CRC check failed')
            for entry in entries:
                if hashlib.sha256(zipped.read('TouchDesignerChinese/' + entry['name'])).hexdigest() != entry['sha256']:
                    raise ValueError('Archived payload hash mismatch')
        publish_release(archive, output / archive.name, output / MANIFEST_NAME, manifest, path_field='archive')
    print(output / ARCHIVE_NAME)


if __name__ == '__main__':
    main()
