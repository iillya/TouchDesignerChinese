"""Shared version, core payload contract and transactional package publication."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
import re
import shutil
import struct
import uuid
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
VERSION = re.search(r'^#define TDCH_VERSION "(\d+\.\d+\.\d+)"$', (ROOT / 'source/version.h').read_text('utf-8'), re.MULTILINE).group(1)
CORE_FILES = ('TDChinese.dll', 'translations/dictionary_zh.json',
              'compatibility/native-ui-v1.sig', 'compatibility/palette-ui-v1.templates')
PLUGIN_ABI = int(re.search(r'pluginApiVersion = (\d+);',
                          (ROOT / 'source/native/plugin_api.h').read_text('utf-8')).group(1))

def bounded_bytes(path, limit=32 * 1024 * 1024):
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Oversized payload: ' + str(path))
    return data

def digest(path):
    return hashlib.sha256(bounded_bytes(path)).hexdigest()

def stage_installation_guide(folder, entries):
    source = ROOT / 'source/install-guide.txt'
    if not source.is_file() or source.is_symlink():
        raise ValueError('Missing or linked installation guide')
    data = bounded_bytes(source, 64 * 1024).decode('utf-8').replace('{{VERSION}}', VERSION).encode('utf-8-sig')
    name = f'安装说明{VERSION}.txt'
    (folder / name).write_bytes(data)
    entries.append({'name': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})

def payload_bytes(name, path, core):
    data = bounded_bytes(path)
    expected = core.get('files', {}).get(name)
    if expected and hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Shared payload changed during packaging: ' + name)
    if expected and name != 'TDChinese.dll' and digest(ROOT / name) != expected:
        raise ValueError('Shared source resource changed during packaging: ' + name)
    return data

def core_inputs():
    files = [p for p in (ROOT / 'source/native').iterdir() if p.suffix in ('.cpp', '.h', '.py', '.rc')
             and p.name not in ('plugin_entry.cpp', 'launcher.cpp', 'launcher.rc')]
    files += [ROOT / 'source/version.h', ROOT / 'source/build.ps1',
              ROOT / 'third_party/zydis/Zydis.c', ROOT / 'third_party/zydis/Zydis.h']
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in files}

def shared_core(build):
    if (ROOT / 'RELEASE_VERSION').read_text().strip() != VERSION:
        raise ValueError('Source/release versions differ')
    stamp = json.loads((build / 'core-build-inputs.json').read_text('utf-8-sig'))
    if stamp.get('fontPixelProbe') is not False:
        raise ValueError('Diagnostic or unspecified core build cannot be packaged')
    if (stamp.get('schema') != 'tdch-core-build-v1' or stamp.get('library') != 'TDChinese.dll'
            or stamp.get('inputs') != core_inputs() or stamp.get('librarySHA256') != digest(build / 'TDChinese.dll')):
        raise ValueError('Stale or unverified shared core; rebuild with source/build.ps1')
    if binary_version(build / 'TDChinese.dll') != tuple(map(int, VERSION.split('.'))) + (0,):
        raise ValueError('Shared core binary version mismatch')
    sys.path.insert(0, str(ROOT / 'source/tools'))
    from inspect_host import PE
    image = PE(build / 'TDChinese.dll')
    exports = {entry['name'] for entry in image.exports()}
    if image.machine != 0x8664 or not {'TDCH_GetPluginApi', 'TDCH_LaunchHook', 'TDCH_SdkInitialize'} <= exports:
        raise ValueError('Payload is not the shared x64 localization core')
    hashes = {}
    for name in CORE_FILES:
        path = build / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing or linked shared payload: ' + name)
        hashes[name] = digest(path)
        if name == 'TDChinese.dll' and hashes[name] != stamp['librarySHA256']:
            raise ValueError('Shared core changed during validation; rebuild before packaging')
        if name != 'TDChinese.dll' and hashes[name] != digest(ROOT / name):
            raise ValueError('Shared resource differs from source: ' + name)
    return {'abi': PLUGIN_ABI, 'library': 'TDChinese.dll', 'sha256': hashes['TDChinese.dll'], 'files': hashes}

def binary_version(path):
    """Read fixed PE version data without loading or executing the binary."""
    api = C.WinDLL('version', use_last_error=True)
    api.GetFileVersionInfoSizeW.argtypes = [W.LPCWSTR, C.POINTER(W.DWORD)]
    api.GetFileVersionInfoSizeW.restype = W.DWORD
    api.GetFileVersionInfoW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p]
    api.GetFileVersionInfoW.restype = W.BOOL
    api.VerQueryValueW.argtypes = [C.c_void_p, W.LPCWSTR, C.POINTER(C.c_void_p), C.POINTER(W.UINT)]
    api.VerQueryValueW.restype = W.BOOL
    size = api.GetFileVersionInfoSizeW(str(path), None)
    if not 0 < size <= 1024 * 1024:
        raise ValueError('Missing or oversized binary version resource: ' + str(path))
    data = C.create_string_buffer(size)
    pointer, length = C.c_void_p(), W.UINT()
    if (not api.GetFileVersionInfoW(str(path), 0, size, data) or
            not api.VerQueryValueW(data, '\\', C.byref(pointer), C.byref(length)) or
            not pointer.value or length.value < 52):
        raise ValueError('Invalid binary version resource: ' + str(path))
    fixed = struct.unpack('<13I', C.string_at(pointer, 52))
    if fixed[0] != 0xfeef04bd or fixed[2:4] != fixed[4:6]:
        raise ValueError('Inconsistent file/product version: ' + str(path))
    return (fixed[2] >> 16, fixed[2] & 65535, fixed[3] >> 16, fixed[3] & 65535)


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


def publish_release(stage_installer, destination, manifest_path, manifest, path_field='installer'):
    """Publish an artifact/manifest pair, restoring previous files on failure."""
    if path_field not in ('installer', 'archive'):
        raise ValueError('Unsupported artifact path field')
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
            path_field: str(destination),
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



