{ Delete only installer-owned transaction snapshots.
  Never recurse through ChineseLauncher or unknown directories. Called after a
  successful install or after uninstall restoration succeeds. }
procedure DeleteOwnedFile(FileName: String);
begin
  if FileExists(FileName) and not DeleteFile(FileName) then
    RaiseException('无法清理补丁文件，请关闭占用程序后重试：' + FileName);
end;

procedure PreserveModifiedDictionary;
var
  Source, Expected, Actual, Base, Backup: String;
  Suffix: Integer;
begin
  Source := InstallRoot + '\translations\dictionary_zh.json';
  if not FileExists(Source) then Exit;
  Actual := GetSHA256OfFile(Source);
  Expected := GetIniString('Install', 'DictionarySHA256', '{#DictionarySHA256}', StateFile);
  if CompareText(Actual, Expected) = 0 then Exit;

  { Persist edits outside the managed payload and automatic snapshot cleanup.
    Older installers did not record the baseline; preserve any differing bytes. }
  Base := InstallRoot + '\translations\dictionary_zh.user-backup-' +
    GetDateTimeString('yyyymmdd-hhnnss', '-', ':');
  Backup := Base + '.json';
  Suffix := 0;
  while DirExists(Backup) or FileExists(Backup) do begin
    Suffix := Suffix + 1;
    Backup := Base + '-' + IntToStr(Suffix) + '.json';
  end;
  if not CopyFile(Source, Backup, True) or (GetSHA256OfFile(Backup) <> Actual) then
    RaiseException('无法备份修改过的汉化词库，已停止操作：' + Source);
  Log('Preserved modified dictionary: ' + Backup);
end;

function IsGuideVersion(Version: String): Boolean;
var
  I, Dots: Integer;
begin
  Result := False;
  if (Length(Version) < 5) or (Length(Version) > 23) then Exit;
  Dots := 0;
  for I := 1 to Length(Version) do begin
    if Version[I] = '.' then begin
      if (I = 1) or (I = Length(Version)) then Exit;
      if Version[I - 1] = '.' then Exit;
      Dots := Dots + 1;
    end else if (Version[I] < '0') or (Version[I] > '9') then Exit;
  end;
  Result := Dots = 2;
end;

procedure CleanupPreviousGuide;
var
  Version, FileName, Actual, Expected: String;
begin
  if GetIniString('Install', 'Owner', '', StateFile) <> '{#ProductId}' then Exit;
  Version := GetIniString('Install', 'GuideVersion', '1.0.4', StateFile);
  if (Version = '{#PackageVersion}') or not IsGuideVersion(Version) then Exit;
  FileName := InstallRoot + '\安装说明' + Version + '.txt';
  if not FileExists(FileName) then Exit;
  Actual := GetSHA256OfFile(FileName);
  Expected := GetIniString('Install', 'GuideSHA256', '', StateFile);
  { 1.0.4 had two official guide revisions before storing installer ownership hashes. }
  if (Expected = '') and (Version = '1.0.4') and
     ((Actual = '2d72e648a61efc31613ff66667807a1885d99a3425e3658611215dd928b4f021') or
      (Actual = '39174468275929d95130ec4fb0ba0c0f8d821a5dc89e3bc95f3b48239f0d6b37')) then
    Expected := Actual;
  if (Expected <> '') and (CompareText(Actual, Expected) = 0) then DeleteOwnedFile(FileName);
end;

function IsSnapshotName(Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  if (Length(Name) < 15) or (Length(Name) > 30) then Exit;
  if Name[9] <> '-' then Exit;
  for I := 1 to 15 do
    if (I <> 9) and ((Name[I] < '0') or (Name[I] > '9')) then Exit;
  if Length(Name) > 15 then begin
    if (Length(Name) < 17) or (Name[16] <> '-') then Exit;
    for I := 17 to Length(Name) do
      if (Name[I] < '0') or (Name[I] > '9') then Exit;
  end;
  Result := True;
end;

procedure CleanSnapshot(Directory: String);
var
  I: Integer;
  RecordFile, FileName, Expected: String;
begin
  RecordFile := Directory + '\snapshot.ini';
  if GetIniString('Snapshot', 'Owner', '', RecordFile) <> '{#ProductId}' then Exit;
  { A date-shaped directory is not proof of ownership. Check the complete
    recorded snapshot before deleting anything; preserve user modifications. }
  for I := 0 to GetArrayLength(PayloadNames) do begin
    if I = GetArrayLength(PayloadNames) then FileName := 'install-state.ini'
    else FileName := PayloadNames[I];
    if FileExists(Directory + '\' + FileName) then begin
      Expected := GetIniString('Files', FileName, '', RecordFile);
      if (Expected = '') or (GetSHA256OfFile(Directory + '\' + FileName) <> Expected) then begin
        Log('Preserved unowned or modified backup: ' + Directory);
        Exit;
      end;
    end;
  end;
  for I := 0 to GetArrayLength(PayloadNames) - 1 do
    DeleteOwnedFile(Directory + '\' + PayloadNames[I]);
  DeleteOwnedFile(Directory + '\install-state.ini');
  DeleteOwnedFile(RecordFile);
  RemoveDir(Directory + '\translations');
  RemoveDir(Directory + '\compatibility');
  RemoveDir(Directory);
end;

procedure CleanupInstallerBackups;
var
  Entry: TFindRec;
  Directory: String;
begin
  Directory := InstallRoot + '\.inno\backups';
  if FindFirst(Directory + '\*', Entry) then begin
    try
      repeat
        if ((Entry.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0) and
          ((Entry.Attributes and $400) = 0) and IsSnapshotName(Entry.Name) then
          CleanSnapshot(Directory + '\' + Entry.Name);
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
  RemoveDir(Directory);
end;
