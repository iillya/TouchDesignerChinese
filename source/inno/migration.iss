{ The original registered installer had no install-state.ini. Retire its
  uninstall log before installing, rather than appending legacy delete rules
  to the new log. Keep a verified recovery copy outside transient backups. }
function LegacyRegisteredValue(Name: String; var Value: String): Boolean;
begin
  #ifdef TestMode
  Result := RegQueryStringValue(HKCU,
    'Software\TouchDesignerChinese\InstallerTests\LegacyInstall', Name, Value);
  #else
  Result := RegQueryStringValue(HKLM64,
    'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#ProductId}_is1', Name, Value);
  #endif
end;

function IsRegisteredLegacyInstall: Boolean;
var
  Version, Command, Executable, Name: String;
  I: Integer;
begin
  LegacyUninstaller := '';
  Result := LegacyRegisteredValue('DisplayVersion', Version) and
    LegacyRegisteredValue('UninstallString', Command);
  if not Result then Exit;
  Command := Trim(Command);
  if Length(Command) < 2 then begin Result := False; Exit; end;
  Result := (Command[1] = '"') and (Command[Length(Command)] = '"');
  if not Result then Exit;
  Executable := Copy(Command, 2, Length(Command) - 2);
  Name := ExtractFileName(Executable);
  Result := (Length(Name) = 12) and (CompareText(Copy(Name, 1, 5), 'unins') = 0) and
    (CompareText(Copy(Name, 9, 4), '.exe') = 0) and
    (CompareText(ExtractFileDir(Executable), InstallRoot + '\.inno') = 0);
  if not Result then Exit;
  for I := 6 to 8 do
    if (Name[I] < '0') or (Name[I] > '9') then begin Result := False; Exit; end;
  Result := (Version = '0.1.0') and
    FileExists(InstallRoot + '\manifest.json') and
    FileExists(Executable) and FileExists(ChangeFileExt(Executable, '.dat')) and
    not FileExists(StateFile) and not DirExists(StateFile) and
    not FileExists(InstallRoot + '\.inno\support.dll');
  if Result then LegacyUninstaller := Executable;
end;

procedure CopyRecoveryFile(Source, RelativeName, Recovery: String);
var
  Target: String;
begin
  if not FileExists(Source) then Exit;
  Target := Recovery + '\' + RelativeName;
  if not ForceDirectories(ExtractFileDir(Target)) or
     not CopyFile(Source, Target, True) or
     (GetSHA256OfFile(Source) <> GetSHA256OfFile(Target)) then
    RaiseException('旧版备份校验失败，未开始迁移：' + Source);
end;

function NewRecoveryDirectory: String;
var
  Base: String;
  Suffix: Integer;
begin
  Base := InstallRoot + '\.inno\legacy-backups\' + GetDateTimeString('yyyymmdd-hhnnss', '-', ':');
  Result := Base;
  Suffix := 0;
  while DirExists(Result) or FileExists(Result) do begin
    Suffix := Suffix + 1;
    Result := Base + '-' + IntToStr(Suffix);
  end;
end;

procedure PreserveOwnedLegacyDictionary;
var
  Manifest: AnsiString;
  Recovery, Source: String;
begin
  Source := InstallRoot + '\translations\ui.tsv';
  if not FileExists(Source) or
     (GetIniString('Install', 'Owner', '', StateFile) <> '{#ProductId}') then Exit;
  if not LoadStringFromFile(InstallRoot + '\manifest.json', Manifest) then
    RaiseException('无法读取旧版文件清单，未开始词库升级。');
  { Only the old installer's explicit manifest grants ownership of this name.
    An independently added TSV beside a JSON installation stays untouched. }
  if Pos('"name": "translations/ui.tsv"', String(Manifest)) = 0 then Exit;
  Recovery := NewRecoveryDirectory;
  CopyRecoveryFile(Source, 'translations\ui.tsv', Recovery);
  CopyRecoveryFile(InstallRoot + '\manifest.json', 'manifest.json', Recovery);
  if not SetIniString('Migration', 'Status', 'BackedUp', Recovery + '\migration.ini') then
    RaiseException('旧词库备份记录无法写入，未开始升级。');
  RetiredDictionarySHA256 := GetSHA256OfFile(Recovery + '\translations\ui.tsv');
  LegacyRecovery := Recovery;
end;

procedure RemoveRetiredDictionary;
var
  Source: String;
begin
  if RetiredDictionarySHA256 = '' then Exit;
  Source := InstallRoot + '\translations\ui.tsv';
  if not FileExists(Source) then Exit;
  if GetSHA256OfFile(Source) <> RetiredDictionarySHA256 then begin
    Log('Legacy TSV changed during install; preserved in place.');
    Exit;
  end;
  if not DeleteFile(Source) then
    RaiseException('新词库已安装，但旧词库文件被占用；备份位于：' + LegacyRecovery);
end;

procedure MigrateRegisteredLegacyInstall;
var
  Recovery, Settings, Target: String;
  I, ExitCode: Integer;
begin
  Recovery := NewRecoveryDirectory;
  { The registered 0.1.0 manifest used TSV; new PayloadNames contains JSON. }
  CopyRecoveryFile(InstallRoot + '\translations\ui.tsv', 'translations\ui.tsv', Recovery);
  for I := 0 to GetArrayLength(PayloadNames) - 1 do
    CopyRecoveryFile(InstallRoot + '\' + PayloadNames[I], PayloadNames[I], Recovery);
  CopyRecoveryFile(InstallRoot + '\settings.ini', 'settings.ini', Recovery);
  CopyRecoveryFile(LegacyUninstaller, '.inno\' + ExtractFileName(LegacyUninstaller), Recovery);
  CopyRecoveryFile(ChangeFileExt(LegacyUninstaller, '.dat'),
    '.inno\' + ChangeFileExt(ExtractFileName(LegacyUninstaller), '.dat'), Recovery);
  if not SetIniString('Migration', 'Source', InstallRoot, Recovery + '\migration.ini') or
     not SetIniString('Migration', 'Status', 'BackedUp', Recovery + '\migration.ini') then
    RaiseException('旧版迁移记录无法写入，未开始卸载。');
  LegacyRecovery := Recovery;
  Log('Verified legacy recovery snapshot: ' + Recovery);
  if not Exec(LegacyUninstaller,
    '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG="' + Recovery + '\uninstall.log"',
    InstallRoot, SW_HIDE, ewWaitUntilTerminated, ExitCode) then
    RaiseException('无法启动旧补丁卸载程序。备份位于：' + Recovery);
  { User files outside the old payload stay in place. Restore INI bytes before
    installing; even the earliest uninstaller could delete this whole file. }
  Settings := Recovery + '\settings.ini';
  Target := InstallRoot + '\settings.ini';
  if FileExists(Settings) then begin
    if not ForceDirectories(InstallRoot) or not CopyFile(Settings, Target, False) or
       (GetSHA256OfFile(Settings) <> GetSHA256OfFile(Target)) then
      RaiseException('无法恢复原设置。备份位于：' + Recovery);
  end;
  if ExitCode <> 0 then
    RaiseException('旧补丁卸载未完成（' + IntToStr(ExitCode) + '）。未安装新文件，原设置已保留；备份位于：' + Recovery);
  if not SetIniString('Migration', 'Status', 'LegacyRemoved', Recovery + '\migration.ini') then
    RaiseException('旧版已移除，但迁移记录无法更新。备份位于：' + Recovery);
end;
