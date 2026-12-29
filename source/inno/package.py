"""Build an allowlisted installer without staging/build files in the project."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source'))
sys.path.insert(0, str(ROOT / 'source/tools'))
from package_common import (VERSION, CORE_FILES, binary_version, bounded_bytes, digest, payload_bytes,
                            publish_release, shared_core, stage_installation_guide)
from audit_dictionary import dictionary_bytes


def installer_binary_hashes(build):
    launcher = json.loads(bounded_bytes(build / 'core-build-inputs.json'))['launcherBuild']
    support = json.loads(bounded_bytes(build / 'support-build-inputs.json'))
    records = {
        'TDChineseLauncher.exe': (launcher, ('source/native/launcher.cpp', 'source/native/launcher.rc',
            'source/native/launch_protocol.h', 'source/version.h', 'source/build.ps1', 'icon/touchdesigner.ico')),
        'installer-support.dll': (support, ('source/inno/support.cpp', 'source/inno/install_process.h',
            'source/inno/install_paths.h', 'source/native/runtime.rc', 'source/version.h', 'source/build_inno.ps1')),
    }
    hashes = {}
    for name, (record, files) in records.items():
        path = build / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Missing or linked installer binary: {name}')
        current = digest(path)
        if record['inputs'] != {file: digest(ROOT / file) for file in files} or record['sha256'] != current:
            raise ValueError(f'Stale or unverified installer binary: {name}')
        hashes[name] = current
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--iscc', type=Path, default=ROOT.parent / '_ThirdParty/InnoSetup/7.1.0/ISCC.exe')
    parser.add_argument('--test-mode', action='store_true')
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT or ROOT in output.parents:
        parser.error('Compile the installer outside the project; publish only a verified final package.')
    if not args.iscc.is_file():
        parser.error('Inno Setup compiler is missing; pass --iscc.')
    core = shared_core(args.build)
    installer_hashes = installer_binary_hashes(args.build)
    runtime = {name: args.build / name for name in CORE_FILES}
    runtime.update({
        'touchdesigner.ico': ROOT / 'icon/touchdesigner.ico',
        'TDChineseLauncher.exe': args.build / 'TDChineseLauncher.exe',
        'README.md': ROOT / 'README.md',
        'VALIDATION.md': ROOT / 'VALIDATION.md',
        'LICENSE': ROOT / 'LICENSE',
    })
    support = args.build / 'installer-support.dll'
    output.mkdir(parents=True, exist_ok=True)
    compiled_name = 'TouchDesignerChineseInstaller.exe'
    installer = output / (compiled_name if args.test_mode else f'TouchDesignerChineseInstaller{VERSION}.exe')
    receipt = output / ('package-build.json' if args.test_mode else f'installer-build{VERSION}.json')
    if installer.is_symlink():
        raise ValueError('Installer output must not be a symbolic link')
    with tempfile.TemporaryDirectory(prefix='TouchDesignerChinese-package-') as temporary:
        stage = Path(temporary)
        entries = []
        for name, source in runtime.items():
            if not source.is_file() or source.is_symlink():
                raise ValueError('Missing or unsafe payload: ' + str(source))
            data = payload_bytes(name, source, core)
            content_hash = hashlib.sha256(data).hexdigest()
            if name in installer_hashes and content_hash != installer_hashes[name]:
                raise ValueError(f'Installer binary changed during staging: {name}')
            if name == 'translations/dictionary_zh.json':
                dictionary_bytes(data, str(source))
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            entries.append({'name': name, 'size': len(data), 'sha256': content_hash})
        stage_installation_guide(stage, entries)
        guide_hash = entries[-1]['sha256']
        expected_version = tuple(map(int, VERSION.split('.'))) + (0,)
        binary_versions = {}
        staged_support = stage / 'support.dll'
        support_bytes = bounded_bytes(support)
        if hashlib.sha256(support_bytes).hexdigest() != installer_hashes['installer-support.dll']:
            raise ValueError('Installer support changed during staging')
        staged_support.write_bytes(support_bytes)
        for name, path in [('TDChinese.dll', stage / 'TDChinese.dll'),
                           ('TDChineseLauncher.exe', stage / 'TDChineseLauncher.exe'),
                           ('installer-support.dll', staged_support)]:
            actual = binary_version(path)
            if actual != expected_version:
                raise ValueError(f'Stale binary {name}: {actual}; expected {expected_version}. Rebuild first.')
            binary_versions[name] = '.'.join(map(str, actual))
        (stage / 'manifest.json').write_text(json.dumps({'version': VERSION, 'isolatedTest': args.test_mode,
                                                       'files': entries, 'sharedCore': core}, indent=2), 'utf-8')
        # Generate explicit file and ownership tables from the same staged snapshot.
        files, code = [], [f'SetArrayLength(PayloadNames, {len(entries) + 1});']
        for index, name in enumerate([e['name'] for e in entries] + ['manifest.json']):
            relative = Path(name)
            source = str(stage / relative)
            if any(c in source for c in '\r\n"{}'):
                raise ValueError('Unsupported Inno payload path')
            target = '{app}\\ChineseLauncher' + ('\\' + str(relative.parent) if relative.parent != Path('.') else '')
            files.append(f'Source: "{source}"; DestDir: "{target}"; Flags: ignoreversion')
            escaped = name.replace('/', '\\').replace("'", "''")
            code.append(f"PayloadNames[{index}] := '{escaped}';")
        include = stage / 'payload.iss'
        ownership = stage / 'payload-code.iss'
        include.write_text('\n'.join(files), 'utf-8-sig')
        ownership.write_text('\n'.join(code), 'utf-8-sig')
        compiled = stage / 'compiled'
        compiled.mkdir()
        command = [str(args.iscc), '/Qp', '/DPayloadInclude=' + str(include),
                   '/DPayloadCode=' + str(ownership), '/DSupportDll=' + str(staged_support),
                   '/DSetupIcon=' + str(stage / 'touchdesigner.ico'),
                   '/DDictionarySHA256=' + core['files']['translations/dictionary_zh.json'],
                   '/DGuideSHA256=' + guide_hash,
                   '/DPackageVersion=' + VERSION, '/DPackageOutput=' + str(compiled)]
        if args.test_mode:
            command.append('/DTestMode=1')
        command.append(str(Path(__file__).with_name('TouchDesignerChinese.iss')))
        subprocess.run(command, check=True)
        publish_release(compiled / compiled_name, installer, receipt, {
            'version': VERSION, 'files': entries, 'isolatedTest': args.test_mode,
            'binaryVersions': binary_versions, 'sharedCore': core,
            'supportSHA256': hashlib.sha256(support_bytes).hexdigest(),
        })
    print(installer)


if __name__ == '__main__':
    main()
