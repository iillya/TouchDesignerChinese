"""Read-only checks for generated artifacts in the source checkout."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATED = {'.obj', '.lib', '.exp', '.dll', '.exe', '.pdb', '.ilk', '.idb',
             '.pch', '.pyc', '.tmp', '.dmp', '.log', '.toe', '.toc', '.bkp1'}
CACHES = {'__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache'}


def external_output(path):
    destination = Path(path).resolve()
    if destination == ROOT or ROOT in destination.parents:
        raise ValueError('Write diagnostic output outside the source project')
    return destination


def inspect_dist(dist, version, names):
    pairs = (
        (f'TouchDesignerChineseInstaller{version}.exe', f'installer-build{version}.json'),
        (f'TouchDesignerChinesePlugin{version}.zip', f'plugin-build{version}.json'),
    )
    allowed = {'安装说明.txt', *(name for pair in pairs for name in pair)}
    findings = [f'dist/{name}: unexpected deliverable' for name in names - allowed]
    cores = []
    for artifact, record in pairs:
        if artifact not in names and record not in names:
            continue
        try:
            if (dist / artifact).is_symlink() or (dist / record).is_symlink():
                raise ValueError('linked deliverable')
            metadata = json.loads((dist / record).read_text('utf-8-sig'))
            digest = hashlib.sha256()
            with (dist / artifact).open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
            if (metadata['version'] != version or metadata['sha256'] != digest.hexdigest()
                    or not isinstance(metadata['sharedCore'], dict) or not metadata['sharedCore']):
                raise ValueError('package receipt differs')
            cores.append(metadata['sharedCore'])
        except (OSError, ValueError, KeyError, TypeError):
            findings.append(f'dist/{artifact}: missing or unverified package receipt')
    if len(cores) == 2 and cores[0] != cores[1]:
        findings.append('dist: installer and plugin shared cores differ')
    return findings


def inspect_workspace(root=ROOT):
    root = Path(root).resolve()
    version = (root / 'RELEASE_VERSION').read_text('utf-8').strip()
    findings = []
    for current, folders, files in os.walk(root, followlinks=False):
        directory = Path(current)
        folders[:] = [name for name in folders if name != '.git']
        if directory == root / 'dist':
            findings.extend(f'dist/{name}: unexpected directory' for name in folders)
            findings.extend(inspect_dist(directory, version, set(files)))
            folders.clear()
            continue
        for name in list(folders):
            path = directory / name
            if path.is_symlink() or getattr(path.stat(), 'st_file_attributes', 0) & 0x400:
                findings.append(path.relative_to(root).as_posix() + ': linked directory')
                folders.remove(name)
            elif name in CACHES or name.lower().endswith('.toe.dir') or (directory == root and name == 'build'):
                findings.append(path.relative_to(root).as_posix() + ': generated directory')
                folders.remove(name)
        for name in files:
            path = directory / name
            relative = path.relative_to(root)
            if path.suffix.lower() in GENERATED:
                findings.append(relative.as_posix() + ': generated file')
    return sorted(findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    findings = inspect_workspace()
    print(json.dumps({'clean': not findings, 'findings': findings}, ensure_ascii=False))
    return 1 if findings else 0


if __name__ == '__main__':
    raise SystemExit(main())
