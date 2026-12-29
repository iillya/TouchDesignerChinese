"""Exercise installer features using only a fresh TEMP host and private HKCU keys."""
import argparse
import configparser
import ctypes as C
from ctypes import wintypes as W
from _ctypes import FreeLibrary
import json
from pathlib import Path
import shutil
import sys
import tempfile
import subprocess
import uuid
import winreg as R
from datetime import datetime, timedelta

sys.dont_write_bytecode = True
from installer_boundary import private_process, digest
from run_host import STARTUPINFO, PROCESS_INFORMATION

BASE = r'Software\TouchDesignerChinese\InstallerTests\Classes'
PROGID = 'TouchDesignerChinese.Project'


def verify_busy(payload, host):
    """Hold only our launcher's error dialog on a private, never-selected desktop."""
    kernel = C.WinDLL('kernel32', use_last_error=True)
    user = C.WinDLL('user32', use_last_error=True)
    user.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]
    user.CreateDesktopW.restype = W.HANDLE
    user.CloseDesktop.argtypes = [W.HANDLE]
    kernel.CreateProcessW.argtypes = [W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p, W.BOOL,
        W.DWORD, C.c_void_p, W.LPCWSTR, C.POINTER(STARTUPINFO), C.POINTER(PROCESS_INFORMATION)]
    kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    kernel.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    library = C.WinDLL(str(payload / '.inno/support.dll'))
    library.CheckTarget.argtypes = [W.LPCWSTR, W.BOOL, W.LPWSTR, W.UINT]
    library.CheckTarget.restype = W.BOOL
    message = C.create_unicode_buffer(1024)
    name = 'TDChineseBusy_' + uuid.uuid4().hex
    desktop = user.CreateDesktopW(name, None, None, 0, 0x1ff, None)
    assert desktop
    process = PROCESS_INFORMATION()
    started = False
    try:
        assert library.CheckTarget(str(host), True, message, len(message)), message.value
        executable = payload / 'TDChineseLauncher.exe'
        command = C.create_unicode_buffer(subprocess.list2cmdline([
            str(executable), '--host', str(host / 'missing.exe')]))
        startup = STARTUPINFO(cb=C.sizeof(STARTUPINFO), lpDesktop='WinSta0\\' + name)
        assert kernel.CreateProcessW(str(executable), command, None, None, False, 0,
            None, str(payload), C.byref(startup), C.byref(process))
        started = True
        assert kernel.WaitForSingleObject(process.hProcess, 300) == 0x102
        assert not library.CheckTarget(str(host), True, message, len(message))
        assert '正在使用' in message.value, message.value
    finally:
        if started:
            kernel.TerminateProcess(process.hProcess, 125)
            kernel.WaitForSingleObject(process.hProcess, 5000)
            kernel.CloseHandle(process.hThread)
            kernel.CloseHandle(process.hProcess)
        user.CloseDesktop(desktop)
        FreeLibrary(library._handle)


def read(key, name=''):
    try:
        with R.OpenKey(R.HKEY_CURRENT_USER, BASE + '\\' + key) as handle:
            return R.QueryValueEx(handle, name)[0]
    except FileNotFoundError:
        return None


def write(key, value, name='', kind=R.REG_SZ):
    with R.CreateKey(R.HKEY_CURRENT_USER, BASE + '\\' + key) as handle:
        R.SetValueEx(handle, name, 0, kind, value)


def clear(key=BASE):
    assert key == BASE or key.startswith(BASE + '\\')
    try:
        with R.OpenKey(R.HKEY_CURRENT_USER, key, 0, R.KEY_ALL_ACCESS) as handle:
            while True:
                try:
                    child = R.EnumKey(handle, 0)
                except OSError:
                    break
                clear(key + '\\' + child)
        R.DeleteKey(R.HKEY_CURRENT_USER, key)
    except FileNotFoundError:
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installer', type=Path, required=True)
    parser.add_argument('--previous-installer', type=Path)
    parser.add_argument('--installation', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    info = json.loads(args.installer.with_name('package-build.json').read_text('utf-8'))
    if info.get('isolatedTest') is not True or digest(args.installer) != info['sha256']:
        raise ValueError('Only the hash-verified isolated test package is permitted')
    if args.previous_installer:
        previous = json.loads(args.previous_installer.with_name('package-build.json').read_text('utf-8'))
        if previous.get('isolatedTest') is not True or digest(args.previous_installer) != previous['sha256']:
            raise ValueError('Previous installer must also be a verified isolated fixture')
    root = args.root.resolve()
    if not root.is_relative_to(Path(tempfile.gettempdir()).resolve()) or root.exists():
        raise ValueError('Use a fresh directory strictly under TEMP')
    try:
        with R.OpenKey(R.HKEY_CURRENT_USER, BASE) as existing:
            if R.QueryInfoKey(existing)[:2] != (0, 0):
                raise ValueError('Private test registry already exists; refusing to overwrite it')
    except FileNotFoundError:
        pass
    root.mkdir(parents=True)
    binary = root / 'host/bin'
    binary.mkdir(parents=True)
    for name in ('TouchDesigner.exe', 'libTD.dll'):
        shutil.copy2(args.installation / 'bin' / name, binary / name)
    originals = {p.name: digest(p) for p in binary.iterdir()}
    host = binary.parent
    payload = host / 'ChineseLauncher'
    results = []

    def setup(label, tasks='desktopicon,startmenuicon,fileassoc', expected=0):
        code = private_process(args.installer, ['/VERYSILENT', '/SUPPRESSMSGBOXES',
            '/NORESTART', '/DIR=' + str(host), '/TASKS=' + tasks,
            '/LOG=' + str(root / (label + '.log'))])
        assert (code == 0) if expected == 0 else (code != 0), (label, code)
        results.append({'step': label, 'exit': code})

    def uninstall(label):
        uninstallers = list((payload / '.inno').glob('unins*.exe'))
        assert len(uninstallers) == 1, uninstallers
        code = private_process(uninstallers[0], ['/VERYSILENT',
            '/SUPPRESSMSGBOXES', '/NORESTART', '/LOG=' + str(root / (label + '.log'))])
        assert code == 0, (label, code)
        assert originals == {n: digest(binary / n) for n in originals}
        results.append({'step': label, 'exit': code})

    try:
        if args.previous_installer:
            code = private_process(args.previous_installer, ['/VERYSILENT', '/SUPPRESSMSGBOXES',
                '/NORESTART', '/DIR=' + str(host), '/TASKS=', '/LOG=' + str(root / 'previous-json.log')])
            assert code == 0
            results.append({'step': 'previous-json-installed', 'exit': code})
            before_settings = (payload / 'settings.ini').read_bytes()
            dictionary = payload / 'translations/dictionary_zh.json'
            user_dictionary = dictionary.read_bytes() + b'\n\n'
            dictionary.write_bytes(user_dictionary)
            prior_guide = payload / ('安装说明' + previous['version'] + '.txt')
            setup(previous['version'] + '-to-' + info['version'] + '-upgrade', tasks='')
            assert (payload / 'settings.ini').read_bytes() == before_settings
            packaged_dictionary = next(e['sha256'] for e in info['files'] if e['name'] == 'translations/dictionary_zh.json')
            assert digest(dictionary) == packaged_dictionary
            backups = list(dictionary.parent.glob('dictionary_zh.user-backup-*.json'))
            assert len(backups) == 1 and backups[0].read_bytes() == user_dictionary
            if previous['version'] == '1.0.4' and previous['version'] != info['version']:
                assert not prior_guide.exists(), 'Obsolete unmodified 1.0.4 guide remained after upgrade'
            edited_after_upgrade = dictionary.read_bytes() + b'\n\n\n'
            dictionary.write_bytes(edited_after_upgrade)
            uninstall(info['version'] + '-upgrade-uninstalled')
            backups = list(dictionary.parent.glob('dictionary_zh.user-backup-*.json'))
            assert sorted(p.read_bytes() for p in backups) == sorted([user_dictionary, edited_after_upgrade])
            for backup in backups:
                backup.unlink()  # Only backups created by the private test install above.
            old_dictionary = payload / 'translations/ui.tsv'
            setup('fresh-json-with-user-tsv', tasks='')
            old_dictionary.write_text('Independent user file\n', 'utf-8')
            independent_hash = digest(old_dictionary)
            setup('json-upgrade-preserves-unowned-tsv', tasks='')
            assert digest(old_dictionary) == independent_hash
            uninstall('json-with-user-tsv-uninstalled')
            assert digest(old_dictionary) == independent_hash
            old_dictionary.unlink()  # Only the independent file created by this fixture.
        for label, previous in [('absent', None), ('empty', ''), ('previous', 'Original.TD.Project')]:
            if previous is not None:
                write('.toe', previous)
            # A user shortcut at the desired slot must never be claimed by Inno.
            collision = payload / '.inno/Test Desktop - TouchDesigner 中文版.lnk'
            collision.parent.mkdir(parents=True, exist_ok=True)
            collision.write_bytes(b'user shortcut sentinel')
            setup(label + '-install')
            manifest = json.loads((payload / 'manifest.json').read_text('utf-8'))
            expected_files = {
                'TDChinese.dll', 'TDChineseLauncher.exe', 'touchdesigner.ico',
                'translations/dictionary_zh.json', 'compatibility/native-ui-v1.sig',
                'compatibility/palette-ui-v1.templates', 'README.md', 'VALIDATION.md', 'LICENSE',
                '安装说明' + info['version'] + '.txt',
            }
            assert len(manifest['files']) == len(expected_files)
            assert {entry['name'] for entry in manifest['files']} == expected_files
            assert manifest['files'] == info['files'] and manifest['version'] == info['version']
            assert all(digest(payload / e['name']) == e['sha256'] for e in manifest['files'])
            assert digest(payload / '.inno/support.dll') == info['supportSHA256']
            assert read('.toe') == PROGID
            assert read(PROGID + r'\shell\open\command') == f'"{payload / "TDChineseLauncher.exe"}" -- "%1"'
            assert read(PROGID + r'\DefaultIcon') == f'"{payload / "touchdesigner.ico"}",0'
            assert read('.toe\\OpenWithProgids', PROGID) == ''
            assert read(PROGID + r'\Application', 'ApplicationName') == 'TouchDesigner 中文版'
            assert collision.read_bytes() == b'user shortcut sentinel'
            if label == 'absent':
                verify_busy(payload, host)
                results.append({'step': 'owned-launcher-busy-rejected', 'passed': True})
            start = payload / '.inno/Test Start Menu - TouchDesigner 中文版.lnk'
            assert start.is_file()
            settings = payload / 'settings.ini'
            assert str(binary / 'TouchDesigner.exe') in settings.read_text('mbcs')
            with settings.open('a', encoding='mbcs') as output:
                output.write('\n[User]\nKeep=1\n')
            user = payload / 'translations/user-dictionary.tsv'
            user.write_text('user data', 'utf-8')
            if label == 'absent':
                # An ordinary file at the next snapshot name is not ours to
                # overwrite. Cover a bounded clock interval while setup runs.
                backups = payload / '.inno/backups'
                backups.mkdir(parents=True, exist_ok=True)
                now = datetime.now()
                collisions = [backups / (now + timedelta(seconds=i)).strftime('%Y%m%d-%H%M%S') for i in range(-3, 121)]
                for path in collisions:
                    path.write_bytes(b'user snapshot-name collision')
                unowned_backup = backups / '20000101-000000'
                unowned_backup.mkdir()
                sentinel = unowned_backup / 'TDChinese.dll'
                sentinel.write_bytes(b'user directory with payload filename')
                modified_backup = backups / '20000102-000000'
                modified_backup.mkdir()
                modified = modified_backup / 'TDChinese.dll'
                modified.write_bytes(b'user modified backup')
                state = configparser.ConfigParser()
                state.read(payload / '.inno/install-state.ini', encoding='mbcs')
                marker = modified_backup / 'snapshot.ini'
                marker.write_text('[Snapshot]\nOwner=' + state['Install']['Owner'] +
                                  '\n[Files]\nTDChinese.dll=' + '0' * 64 + '\n', 'ascii')
                setup('snapshot-file-collision-upgrade')
                assert all(path.read_bytes() == b'user snapshot-name collision' for path in collisions)
                assert sentinel.read_bytes() == b'user directory with payload filename'
                assert modified.read_bytes() == b'user modified backup' and marker.is_file()
                for path in collisions:
                    path.unlink()  # Exact files created by this fixture.
                sentinel.unlink(); unowned_backup.rmdir()
                modified.unlink(); marker.unlink(); modified_backup.rmdir()
                backups.rmdir()
            setup(label + '-upgrade')
            assert 'Pre-install recovery snapshot:' in (root / (label + '-upgrade.log')).read_text('utf-8-sig')
            assert not (payload / '.inno/backups').exists()
            setup(label + '-deselect', 'desktopicon,startmenuicon')
            assert read('.toe') == previous
            assert read(PROGID + r'\shell\open\command') is None
            setup(label + '-reselect')
            assert read('.toe') == PROGID
            uninstall(label + '-uninstall')
            assert read('.toe') == previous
            assert read('.toe\\OpenWithProgids', PROGID) is None
            assert read(PROGID + r'\shell\open\command') is None
            assert all(not (payload / e['name']).exists() for e in manifest['files'])
            assert collision.read_bytes() == b'user shortcut sentinel'
            assert not start.exists()
            assert user.read_text('utf-8') == 'user data'
            assert 'Keep=1' in settings.read_text('mbcs')
            # Remove only files this test created, never an arbitrary subtree.
            collision.unlink()
            clear()
        write('.toe', 'Original.Before')
        setup('user-change-install')
        write('.toe', 'User.Chosen.After')
        write(PROGID + r'\shell\custom\command', 'user custom command')
        write(PROGID + r'\DefaultIcon', 'user custom icon')
        uninstall('user-change-uninstall')
        assert read('.toe') == 'User.Chosen.After'
        assert read(PROGID + r'\shell\custom\command') == 'user custom command'
        assert read(PROGID + r'\DefaultIcon') == 'user custom icon'
        assert read(PROGID + r'\shell\open\command') is None
        clear()
        for kind, original in [(R.REG_SZ, 'user data'), (R.REG_BINARY, b'\x00\xff')]:
            write('.toe\\OpenWithProgids', original, PROGID, kind)
            setup('preserve-openwith-' + str(kind))
            with R.OpenKey(R.HKEY_CURRENT_USER, BASE + r'\.toe\OpenWithProgids') as key:
                assert R.QueryValueEx(key, PROGID) == (original, kind)
            uninstall('preserve-openwith-' + str(kind) + '-uninstall')
            with R.OpenKey(R.HKEY_CURRENT_USER, BASE + r'\.toe\OpenWithProgids') as key:
                assert R.QueryValueEx(key, PROGID) == (original, kind)
            clear()
        write(PROGID, 'foreign class')
        setup('foreign-association-warning-core-installed')
        assert read(PROGID) == 'foreign class' and (payload / 'TDChinese.dll').is_file()
        config = configparser.ConfigParser()
        config.read(payload / '.inno/install-state.ini', encoding='mbcs')
        assert config['Install']['Warnings']
        uninstall('foreign-association-core-uninstall')
        assert read(PROGID) == 'foreign class'
        clear()
        write('.toe', b'invalid string type', kind=R.REG_BINARY)
        setup('invalid-association-warning-core-installed')
        assert read('.toe') == b'invalid string type' and (payload / 'TDChinese.dll').is_file()
        config.read(payload / '.inno/install-state.ini', encoding='mbcs')
        assert config['Install']['Warnings']
        uninstall('invalid-association-core-uninstall')
        assert read('.toe') == b'invalid string type'
        clear()
        # Pre-existing unowned payload is rejected, without overwriting it.
        unowned = payload / 'TDChinese.dll'
        unowned.write_bytes(b'user unowned file')
        setup('unowned-payload-rejected', expected=1)
        assert unowned.read_bytes() == b'user unowned file'
        unowned.unlink()
        # A malformed native host fails before any payload is written.
        original = (binary / 'TouchDesigner.exe').read_bytes()
        (binary / 'TouchDesigner.exe').write_bytes(b'MZ invalid')
        try:
            setup('invalid-host-rejected', expected=1)
            assert not (payload / 'TDChinese.dll').exists()
        finally:
            (binary / 'TouchDesigner.exe').write_bytes(original)
        held_library = root / 'held-libTD.dll'
        (binary / 'libTD.dll').rename(held_library)
        (binary / 'libTD.dll').mkdir()
        try:
            setup('directory-instead-of-library-rejected', expected=1)
            assert not (payload / 'TDChinese.dll').exists()
        finally:
            (binary / 'libTD.dll').rmdir()
            held_library.rename(binary / 'libTD.dll')
        assert originals == {n: digest(binary / n) for n in originals}
        (root / 'installer-features.json').write_text(json.dumps({
            'passed': True, 'steps': results, 'hostUnchanged': True,
            'registryScope': BASE, 'fullHostUiTested': False,
        }, ensure_ascii=False, indent=2), 'utf-8')
        print(json.dumps({'passed': True, 'steps': len(results), 'report': str(root / 'installer-features.json')}))
    finally:
        # Restore only this run's private namespace and owned fixture install.
        try:
            if list((payload / '.inno').glob('unins*.exe')):
                uninstall('cleanup-uninstall')
        finally:
            clear()


if __name__ == '__main__':
    main()
