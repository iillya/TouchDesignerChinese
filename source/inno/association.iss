{ A private per-user project ProgID. Never rewrite Derivative's ProgID or
  Windows UserChoice. Isolated test builds use a private HKCU subtree. }
function AssociationBase: String;
begin
  #ifdef TestMode
  Result := 'Software\TouchDesignerChinese\InstallerTests\Classes\';
  #else
  Result := 'Software\Classes\';
  #endif
end;

function AssociationId: String;
begin
  Result := 'TouchDesignerChinese.Project';
end;

function AssociationCommand: String;
begin
  Result := '"' + InstallRoot + '\TDChineseLauncher.exe" -- "%1"';
end;

function AssociationIcon: String;
begin
  Result := '"' + InstallRoot + '\touchdesigner.ico",0';
end;

function ValidateFileAssociation: String;
var
  Current: String;
begin
  Result := '';
  if not WizardIsTaskSelected('fileassoc') then Exit;
  if (GetIniString('FileAssociation', 'Managed', '', StateFile) <> '1') and
     RegKeyExists(HKCU, AssociationBase + AssociationId) then begin
    Result := '已有未归属的中文工程关联，未覆盖现有设置。';
    Exit;
  end;
  if RegValueExists(HKCU, AssociationBase + '.toe', '') and
     not RegQueryStringValue(HKCU, AssociationBase + '.toe', '', Current) then
    Result := '.toe 关联格式异常，未修改原设置。';
end;

function EnsureOpenWith: Boolean;
begin
  { The presence of this value is sufficient. Its data and registry type may
    belong to the user; never replace an existing OpenWith entry. }
  if RegValueExists(HKCU, AssociationBase + '.toe\OpenWithProgids', AssociationId) then
    Result := True
  else
    Result := RegWriteStringValue(HKCU, AssociationBase + '.toe\OpenWithProgids', AssociationId, '');
end;

procedure RestoreFileAssociation;
var
  Base, Current, Previous, Command, Icon: String;
begin
  if GetIniString('FileAssociation', 'Managed', '', StateFile) <> '1' then Exit;
  Base := AssociationBase;
  if RegQueryStringValue(HKCU, Base + '.toe', '', Current) and
     (Current = AssociationId) then begin
    Previous := GetIniString('FileAssociation', 'Previous', '', StateFile);
    if GetIniString('FileAssociation', 'HadDefault', '0', StateFile) = '1' then begin
      if not RegWriteStringValue(HKCU, Base + '.toe', '', Previous) then
        RaiseException('无法恢复 .toe 原有文件关联。');
    end else begin
      if not RegDeleteValue(HKCU, Base + '.toe', '') then
        RaiseException('无法移除 .toe 中文启动关联。');
      RegDeleteKeyIfEmpty(HKCU, Base + '.toe');
    end;
  end;
  if (GetIniString('FileAssociation', 'HadOpenWith', '1', StateFile) = '0') and
     RegQueryStringValue(HKCU, Base + '.toe\OpenWithProgids', AssociationId, Current) and
     (Current = '') then begin
    if not RegDeleteValue(HKCU, Base + '.toe\OpenWithProgids', AssociationId) then
      RaiseException('无法清理工程的打开方式。');
    RegDeleteKeyIfEmpty(HKCU, Base + '.toe\OpenWithProgids');
    RegDeleteKeyIfEmpty(HKCU, Base + '.toe');
  end;
  if RegQueryStringValue(HKCU, Base + AssociationId + '\Application', 'ApplicationName', Current) and
     (Current = 'TouchDesigner 中文版') then begin
    if not RegDeleteValue(HKCU, Base + AssociationId + '\Application', 'ApplicationName') then
      RaiseException('无法清理中文启动器的应用名称。');
    RegDeleteKeyIfEmpty(HKCU, Base + AssociationId + '\Application');
  end;
  { Remove only values written by this installer. Users may add a custom verb
    or other value below our ProgID after installation. }
  if RegQueryStringValue(HKCU, Base + AssociationId + '\shell\open\command', '', Command) and
     (Command = AssociationCommand) then begin
    if not RegDeleteValue(HKCU, Base + AssociationId + '\shell\open\command', '') then
      RaiseException('无法清理中文启动器的打开命令。');
    RegDeleteKeyIfEmpty(HKCU, Base + AssociationId + '\shell\open\command');
    RegDeleteKeyIfEmpty(HKCU, Base + AssociationId + '\shell\open');
    RegDeleteKeyIfEmpty(HKCU, Base + AssociationId + '\shell');
  end;
  { These writes precede the open command during installation. A failed later
    write must still clean each matching value, while preserving user values. }
  if RegQueryStringValue(HKCU, Base + AssociationId + '\DefaultIcon', '', Icon) and
     (Icon = AssociationIcon) then begin
    if not RegDeleteValue(HKCU, Base + AssociationId + '\DefaultIcon', '') then
      RaiseException('无法清理中文启动器的文件图标。');
    RegDeleteKeyIfEmpty(HKCU, Base + AssociationId + '\DefaultIcon');
  end;
  if RegQueryStringValue(HKCU, Base + AssociationId, '', Current) and
     (Current = 'TouchDesigner 工程') then
    if not RegDeleteValue(HKCU, Base + AssociationId, '') then
      RaiseException('无法清理中文启动器的文件类型名称。');
  RegDeleteKeyIfEmpty(HKCU, Base + AssociationId);
  DeleteIniSection('FileAssociation', StateFile);
end;

procedure InstallFileAssociation;
var
  Base, Current, HadDefault, HadOpenWith, Error: String;
begin
  if not WizardIsTaskSelected('fileassoc') then begin
    RestoreFileAssociation;
    Exit;
  end;
  Base := AssociationBase;
  Error := ValidateFileAssociation;
  if Error <> '' then RaiseException(Error);
  Current := '';
  HadDefault := '0';
  if RegValueExists(HKCU, Base + '.toe', '') then begin
    if not RegQueryStringValue(HKCU, Base + '.toe', '', Current) then
      RaiseException('.toe 关联格式异常，未修改原设置。');
    HadDefault := '1';
  end;
  { Keep the original backup across upgrades. }
  if (GetIniString('FileAssociation', 'Managed', '', StateFile) <> '1') or
     (Current <> AssociationId) then begin
    HadOpenWith := GetIniString('FileAssociation', 'HadOpenWith', '0', StateFile);
    if GetIniString('FileAssociation', 'Managed', '', StateFile) <> '1' then begin
      HadOpenWith := '0';
      if RegValueExists(HKCU, Base + '.toe\OpenWithProgids', AssociationId) then
        HadOpenWith := '1';
    end;
    if not SetIniString('FileAssociation', 'Previous', Current, StateFile) or
       not SetIniString('FileAssociation', 'HadDefault', HadDefault, StateFile) or
       not SetIniString('FileAssociation', 'HadOpenWith', HadOpenWith, StateFile) or
       not SetIniString('FileAssociation', 'Managed', '1', StateFile) then
      RaiseException('无法备份原文件关联，未修改原设置。');
  end;
  try
    if not RegWriteStringValue(HKCU, Base + AssociationId, '', 'TouchDesigner 工程') or
       not RegWriteStringValue(HKCU, Base + AssociationId + '\Application', 'ApplicationName', 'TouchDesigner 中文版') or
       not RegWriteStringValue(HKCU, Base + AssociationId + '\DefaultIcon', '', AssociationIcon) or
       not RegWriteStringValue(HKCU, Base + AssociationId + '\shell\open\command', '', AssociationCommand) or
       not EnsureOpenWith or
       not RegWriteStringValue(HKCU, Base + '.toe', '', AssociationId) then
      RaiseException('无法注册 .toe 中文启动关联。');
  except
    RestoreFileAssociation;
    RaiseException('文件关联设置失败，已尝试恢复原设置；请查看安装日志。');
  end;
end;
