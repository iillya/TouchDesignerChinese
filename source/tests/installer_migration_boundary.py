"""Migrate a real legacy test install; never run the production uninstaller."""
import argparse
import configparser
import json
from pathlib import Path
import shutil
import sys
import tempfile
import winreg as R

sys.dont_write_bytecode = True
from installer_boundary import private_process, digest
from installer_features_boundary import BASE, clear

LEGACY = r'Software\TouchDesignerChinese\InstallerTests\LegacyInstall'


def absent(key):
    try:
        with R.OpenKey(R.HKEY_CURRENT_USER, key):
            raise ValueError('Private test registry already exists: ' + key)
    except FileNotFoundError:
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-installer', type=Path, required=True)
    parser.add_argument('--installer', type=Path, required=True)
    parser.add_argument('--installation', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--renumber-uninstaller', action='store_true')
    args = parser.parse_args()
    for installer in (args.legacy_installer, args.installer):
        info = json.loads(installer.with_name('package-build.json').read_text('utf-8'))
        if info.get('isolatedTest') is not True or digest(installer) != info['sha256']:
            raise ValueError('Only verified isolated test installers are permitted')
    target_version = info['version']
    root = args.root.resolve()
    if not root.is_relative_to(Path(tempfile.gettempdir()).resolve()) or root.exists():
        raise ValueError('Use a fresh directory strictly below TEMP')
    absent(BASE)
    absent(LEGACY)
    host = root / '中文 空格 宿主'
    binary = host / 'bin'
    binary.mkdir(parents=True)
    for name in ('TouchDesigner.exe', 'libTD.dll'):
        shutil.copy2(args.installation / 'bin' / name, binary / name)
    host_hashes = {p.name: digest(p) for p in binary.iterdir()}
    payload = host / 'ChineseLauncher'
    results = []
    registered = False

    def setup(installer, label, success=True, tasks=''):
        exit_code = private_process(installer, ['/VERYSILENT', '/SUPPRESSMSGBOXES',
            '/NORESTART', '/DIR=' + str(host), '/TASKS=' + tasks,
            '/LOG=' + str(root / (label + '.log'))])
        assert (exit_code == 0) == success, (label, exit_code)
        results.append({'step': label, 'exit': exit_code})

    def registration(location=None, command=None):
        nonlocal registered
        uninstallers = list((payload / '.inno').glob('unins*.exe'))
        assert len(uninstallers) == 1
        with R.CreateKey(R.HKEY_CURRENT_USER, LEGACY) as key:
            registered = True
            for name, value in {
                'InstallLocation': str(location or host) + '\\',
                'DisplayVersion': '0.1.0',
                'UninstallString': command or ('"' + str(uninstallers[0]) + '"'),
            }.items():
                R.SetValueEx(key, name, 0, R.REG_SZ, value)

    try:
        setup(args.legacy_installer, 'legacy-install')
        legacy_uninstaller = next((payload / '.inno').glob('unins*.exe'))
        if args.renumber_uninstaller:
            # The registry names the executable; the numeric filename is not
            # an identity guarantee. Move only this fixture's two owned files.
            numbered = legacy_uninstaller.with_name('unins001.exe')
            legacy_uninstaller.with_suffix('.dat').rename(numbered.with_suffix('.dat'))
            legacy_uninstaller.rename(numbered)
            legacy_uninstaller = numbered
            results.append({'step': 'registered-uninstaller-number-changed', 'passed': True})
            assert legacy_uninstaller.name != 'unins000.exe'
        manifest = json.loads((payload / 'manifest.json').read_text('utf-8'))
        assert manifest['version'] == '0.1.0'
        settings = payload / 'settings.ini'
        settings.write_text('[Host]\nExecutable=' + str(binary / 'TouchDesigner.exe') +
            '\n[User]\nKeep=雪人☃\n', encoding='utf-16')
        custom = payload / 'translations/user-dictionary.tsv'
        custom.write_text('Keep user dictionary\n', 'utf-8')
        dictionary = payload / 'translations/ui.tsv'  # The registered 0.1.0 fixture used TSV.
        with dictionary.open('a', encoding='utf-8') as output:
            output.write('\nUser changed legacy dictionary\t用户自改旧词库\n')
        names = [e['name'] for e in manifest['files']] + ['manifest.json', 'settings.ini',
            '.inno/' + legacy_uninstaller.name, '.inno/' + legacy_uninstaller.with_suffix('.dat').name]
        before = {name: digest(payload / name) for name in names}

        def unchanged():
            assert before == {name: digest(payload / name) for name in names}

        setup(args.installer, 'unregistered-rejected', False)
        unchanged()
        registration(location=root / 'different-host')
        setup(args.installer, 'different-location-rejected', False)
        unchanged()
        registration(command='"' + str(legacy_uninstaller) + '" /extra')
        setup(args.installer, 'unexpected-uninstall-command-rejected', False)
        unchanged()
        registration()
        state = payload / '.inno/install-state.ini'
        state.write_text('[Install]\nOwner=OtherInstaller\n', 'utf-8')
        setup(args.installer, 'foreign-owner-rejected', False)
        unchanged()
        state.unlink()
        with R.CreateKey(R.HKEY_CURRENT_USER, BASE + r'\TouchDesignerChinese.Project') as key:
            R.SetValueEx(key, '', 0, R.REG_SZ, 'foreign class')
        setup(args.installer, 'association-conflict-before-legacy-removal', False, tasks='fileassoc')
        unchanged()
        clear()
        blocked = payload / '.inno/legacy-backups'
        blocked.write_bytes(b'Block recovery directory creation')
        setup(args.installer, 'backup-failure-leaves-legacy-intact', False)
        unchanged()
        blocked.unlink()
        tasks = 'desktopicon,startmenuicon,fileassoc'
        setup(args.installer, 'registered-legacy-migrated', tasks=tasks)
        config = configparser.ConfigParser()
        config.read(state, encoding='mbcs')
        recovery = Path(config['Install']['LegacyRecovery'])
        assert recovery.is_relative_to(payload / '.inno/legacy-backups')
        assert all(digest(recovery / name) == expected for name, expected in before.items())
        assert 'Keep=雪人☃' in settings.read_text('utf-16')
        assert custom.read_text('utf-8') == 'Keep user dictionary\n'
        migrated = json.loads((payload / 'manifest.json').read_text('utf-8'))
        assert migrated['version'] == target_version
        assert all(digest(payload / e['name']) == e['sha256'] for e in migrated['files'])
        assert config['Install']['Owner'] == 'TouchDesignerChinese.IsolatedTests'
        shortcuts = [payload / ('.inno/' + prefix + 'TouchDesigner 中文版.lnk')
            for prefix in ('Test Desktop - ', 'Test Start Menu - ')]
        assert all(path.is_file() for path in shortcuts)
        for path in shortcuts:
            assert 'touchdesigner.ico'.encode('utf-16-le') in path.read_bytes()
        setup(args.installer, 'migrated-install-upgraded-again', tasks=tasks)
        assert all(digest(recovery / name) == expected for name, expected in before.items())
        uninstallers = list((payload / '.inno').glob('unins*.exe'))
        assert len(uninstallers) == 1
        code = private_process(uninstallers[0], ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'])
        assert code == 0
        results.append({'step': 'migrated-install-uninstalled', 'exit': code})
        assert all(not (payload / e['name']).exists() for e in migrated['files'])
        assert all(not path.exists() for path in shortcuts)
        assert 'Keep=雪人☃' in settings.read_text('utf-16')
        assert custom.read_text('utf-8') == 'Keep user dictionary\n'
        assert all(digest(recovery / name) == expected for name, expected in before.items())
        assert host_hashes == {name: digest(binary / name) for name in host_hashes}
        report = {'passed': True, 'steps': results, 'recovery': str(recovery),
            'verifiedRecoveryFiles': len(before), 'userSettingsPreservedAfterUninstall': True,
            'userDictionaryPreserved': True, 'hostUnchanged': True}
        (root / 'migration-boundary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
        print(json.dumps({'passed': True, 'steps': len(results), 'recoveryFiles': len(before)}))
    finally:
        try:
            for uninstaller in (payload / '.inno').glob('unins*.exe'):
                private_process(uninstaller, ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'])
        finally:
            if registered:
                R.DeleteKey(R.HKEY_CURRENT_USER, LEGACY)
            clear()


if __name__ == '__main__':
    main()
