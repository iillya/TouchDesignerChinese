"""Build an allowlisted installer without staging/build files in the project."""
import argparse
import hashlib
import json
import os
import re
import shutil
import uuid
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source/tools'))
from audit_dictionary import dictionary_bytes, MAX_DICTIONARY_BYTES
VERSION = re.search(r'^#define TDCH_VERSION "(\d+\.\d+\.\d+)"$',
                    (ROOT / 'source/version.h').read_text('utf-8'), re.MULTILINE).group(1)


def publish_manifest(build, filename, manifest):
    """Keep the previous complete manifest if writing its replacement fails."""
    destination = build / filename
    temporary = build / (filename + ".new-" + uuid.uuid4().hex)
    try:
        with temporary.open("x", encoding="utf-8") as output:
            json.dump(manifest, output, ensure_ascii=False, indent=2)
            output.write("\n")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def publish_release(stage_installer, destination, manifest_path, manifest):
    """Publish a release pair, restoring both previous files on any failure."""
    previous_installer = destination.is_file()
    previous_manifest = manifest_path.is_file()
    if previous_installer != previous_manifest:
        raise RuntimeError("Existing installer and manifest are incomplete")
    token = uuid.uuid4().hex
    publish = destination.parent / (destination.name + ".new-" + token)
    installer_backup = destination.parent / (destination.name + ".old-" + token)
    manifest_backup = manifest_path.parent / (manifest_path.name + ".old-" + token)
    replaced_installer = False
    rollback_failed = False
    try:
        with stage_installer.open("rb") as source, publish.open("xb") as output:
            shutil.copyfileobj(source, output)
        release_manifest = {
            **manifest,
            "installer": str(destination),
            "sha256": hashlib.sha256(publish.read_bytes()).hexdigest(),
        }
        if previous_installer:
            with destination.open("rb") as source, installer_backup.open("xb") as output:
                shutil.copyfileobj(source, output)
            with manifest_path.open("rb") as source, manifest_backup.open("xb") as output:
                shutil.copyfileobj(source, output)
        os.replace(publish, destination)
        replaced_installer = True
        publish_manifest(manifest_path.parent, manifest_path.name, release_manifest)
    except BaseException:
        if replaced_installer:
            rollback_errors = []
            try:
                if previous_installer:
                    os.replace(installer_backup, destination)
                else:
                    destination.unlink(missing_ok=True)
            except BaseException as error:
                rollback_errors.append(error)
            try:
                if previous_manifest:
                    os.replace(manifest_backup, manifest_path)
                else:
                    manifest_path.unlink(missing_ok=True)
            except BaseException as error:
                rollback_errors.append(error)
            if rollback_errors:
                rollback_failed = True
                retained = [str(path) for path in (installer_backup, manifest_backup)
                            if path.is_file()]
                raise RuntimeError(
                    "Release rollback failed; remaining recovery copies: " +
                    (", ".join(retained) if retained else "none")
                ) from rollback_errors[0]
        raise
    finally:
        publish.unlink(missing_ok=True)
        if not rollback_failed:
            installer_backup.unlink(missing_ok=True)
            manifest_backup.unlink(missing_ok=True)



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
    runtime = {
        'touchdesigner.ico': ROOT / 'icon/touchdesigner.ico',
        'TDChinese.dll': args.build / 'TDChinese.dll',
        'TDChineseLauncher.exe': args.build / 'TDChineseLauncher.exe',
        'translations/dictionary_zh.json': args.build / 'translations/dictionary_zh.json',
        'compatibility/native-ui-v1.sig': args.build / 'compatibility/native-ui-v1.sig',
        'compatibility/palette-ui-v1.templates': args.build / 'compatibility/palette-ui-v1.templates',
        'README.md': ROOT / 'README.md',
        'VALIDATION.md': ROOT / 'VALIDATION.md',
        'LICENSE': ROOT / 'LICENSE',
    }
    support = args.build / 'installer-support.dll'
    if not support.is_file() or support.is_symlink():
        parser.error('Build installer-support.dll with source/build_inno.ps1 first.')
    output.mkdir(parents=True, exist_ok=True)
    installer = output / 'TouchDesignerChineseInstaller.exe'
    if installer.is_symlink():
        raise ValueError('Installer output must not be a symbolic link')
    with tempfile.TemporaryDirectory(prefix='TouchDesignerChinese-package-') as temporary:
        stage = Path(temporary)
        entries = []
        for name, source in runtime.items():
            if not source.is_file() or source.is_symlink():
                raise ValueError('Missing or unsafe payload: ' + str(source))
            if name == 'translations/dictionary_zh.json':
                with source.open('rb') as stream:
                    data = stream.read(MAX_DICTIONARY_BYTES + 1)
                dictionary_bytes(data, str(source))
            else:
                data = source.read_bytes()
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            entries.append({'name': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        (stage / 'manifest.json').write_text(json.dumps({'version': VERSION, 'isolatedTest': args.test_mode,
                                                       'files': entries}, indent=2), 'utf-8')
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
        staged_support = stage / 'support.dll'
        support_bytes = support.read_bytes()
        staged_support.write_bytes(support_bytes)
        compiled = stage / 'compiled'
        compiled.mkdir()
        command = [str(args.iscc), '/Qp', '/DPayloadInclude=' + str(include),
                   '/DPayloadCode=' + str(ownership), '/DSupportDll=' + str(staged_support),
                   '/DSetupIcon=' + str(stage / 'touchdesigner.ico'),
                   '/DPackageVersion=' + VERSION, '/DPackageOutput=' + str(compiled)]
        if args.test_mode:
            command.append('/DTestMode=1')
        command.append(str(Path(__file__).with_name('TouchDesignerChinese.iss')))
        subprocess.run(command, check=True)
        publish_release(compiled / installer.name, installer, output / 'package-build.json', {
            'version': VERSION, 'files': entries, 'isolatedTest': args.test_mode,
            'supportSHA256': hashlib.sha256(support_bytes).hexdigest(),
        })
    print(installer)


if __name__ == '__main__':
    main()
