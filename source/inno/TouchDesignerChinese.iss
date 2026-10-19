; Inno Setup is the sole supported installer. Runtime payload is allowlisted.
#ifndef PayloadInclude
  #error Build using source/inno/package.py
#endif
#define ProductId "TouchDesignerChinese"
#define ProductName "TouchDesigner 中文显示补丁"
#ifdef TestMode
  #define ProductId "TouchDesignerChinese.IsolatedTests"
  #define ProductName "TouchDesigner Isolated Tests"
#endif

[Setup]
AppId={#ProductId}
AppName={#ProductName}
AppVersion={#PackageVersion}
VersionInfoVersion={#PackageVersion}
VersionInfoProductVersion={#PackageVersion}
AppPublisher=神说要凑数
AppPublisherURL=https://space.bilibili.com/281243426
DefaultDirName={autopf}\Derivative\TouchDesigner
AppendDefaultDirName=no
DisableDirPage=no
DirExistsWarning=no
DisableProgramGroupPage=yes
UsePreviousTasks=no
UninstallFilesDir={app}\ChineseLauncher\.inno
UninstallDisplayIcon={app}\ChineseLauncher\touchdesigner.ico
OutputDir={#PackageOutput}
OutputBaseFilename=TouchDesignerChineseInstaller
SetupIconFile={#SetupIcon}
SetupArchitecture=x64
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.14393
WizardStyle=modern light windows11
WizardSizePercent=110
WizardImageFile=
WizardSmallImageFile=
Compression=lzma2
SolidCompression=yes
CloseApplications=no
RestartApplications=no
RestartIfNeededByRun=no
ChangesAssociations=yes
SetupLogging=yes
UninstallLogging=no
#ifdef TestMode
PrivilegesRequired=lowest
CreateUninstallRegKey=no
#else
PrivilegesRequired=admin
#endif

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[LangOptions]
DialogFontName=Microsoft YaHei UI
DialogFontSize=10

[Messages]
SelectDirLabel3=请选择 TouchDesigner 安装根目录（包含 bin 文件夹）。补丁只写入其下的 ChineseLauncher 文件夹。
FinishedLabel=中文显示补丁已安装。使用 TouchDesigner 中文版快捷方式启动；默认 F12，或左键“中/英”切换语言，右键修改快捷键。勾选工程关联后可双击 .toe 工程启动。%n%n卸载会恢复仍由本补丁管理的工程关联，并保留自行添加的文件。若 Windows 已指定其他默认应用，可在“打开方式”中选择 TouchDesigner 中文版。

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"
Name: "startmenuicon"; Description: "创建开始菜单快捷方式（所有用户）"
Name: "fileassoc"; Description: "使用 TouchDesigner 中文版打开 .toe 工程（当前用户）"



[Files]
Source: "{#SupportDll}"; DestDir: "{app}\ChineseLauncher\.inno"; DestName: "support.dll"; Flags: ignoreversion
#include PayloadInclude

#ifdef TestMode
  #define DesktopShortcutDir "{app}\ChineseLauncher\.inno"
  #define StartMenuShortcutDir "{app}\ChineseLauncher\.inno"
  #define DesktopShortcutPrefix "Test Desktop - "
  #define StartMenuShortcutPrefix "Test Start Menu - "
#else
  #define DesktopShortcutDir "{autodesktop}"
  #define StartMenuShortcutDir "{autoprograms}"
  #define DesktopShortcutPrefix ""
  #define StartMenuShortcutPrefix ""
#endif

[INI]
Filename: "{app}\ChineseLauncher\settings.ini"; Section: "Host"; Key: "Executable"; String: "{app}\bin\TouchDesigner.exe"; Flags: uninsdeleteentry uninsdeletesectionifempty

[Icons]
Name: "{#DesktopShortcutDir}\{#DesktopShortcutPrefix}TouchDesigner 中文版"; Filename: "{app}\ChineseLauncher\TDChineseLauncher.exe"; WorkingDir: "{app}\bin"; IconFilename: "{app}\ChineseLauncher\touchdesigner.ico"; Tasks: desktopicon; Check: ShortcutSlotAvailable('{#DesktopShortcutDir}\{#DesktopShortcutPrefix}TouchDesigner 中文版.lnk')
Name: "{#StartMenuShortcutDir}\{#StartMenuShortcutPrefix}TouchDesigner 中文版"; Filename: "{app}\ChineseLauncher\TDChineseLauncher.exe"; WorkingDir: "{app}\bin"; IconFilename: "{app}\ChineseLauncher\touchdesigner.ico"; Tasks: startmenuicon; Check: ShortcutSlotAvailable('{#StartMenuShortcutDir}\{#StartMenuShortcutPrefix}TouchDesigner 中文版.lnk')

[Code]
var
  PayloadNames: TArrayOfString;
  LegacyRecovery: String;
  LegacyUninstaller: String;
  RetiredDictionarySHA256: String;

function CheckTargetEx(Directory: String; CheckVersion, CheckRunning: Boolean; Message: String; Capacity: Cardinal): Boolean;
external 'CheckTargetEx@files:support.dll stdcall setuponly';
function QueryInstallProcesses(Directory: String): Integer;
external 'QueryInstallProcesses@files:support.dll stdcall setuponly';
function StopInstallProcesses(Directory: String; var Stopped: Cardinal; Message: String; Capacity: Cardinal): Boolean;
external 'StopInstallProcesses@files:support.dll stdcall setuponly';

function CheckTarget(Directory: String; CheckVersion: Boolean; Message: String; Capacity: Cardinal): Boolean;
external 'CheckTarget@files:support.dll stdcall setuponly';
function CheckTargetUninstall(Directory: String; CheckVersion: Boolean; Message: String; Capacity: Cardinal): Boolean;
external 'CheckTarget@{app}\ChineseLauncher\.inno\support.dll stdcall uninstallonly delayload';
procedure InitPayload;
begin
  { Generated from the same explicit payload allowlist as the native packer. }
  #include PayloadCode
end;

function InstallRoot: String;
begin
  Result := AddBackslash(ExpandConstant('{app}')) + 'ChineseLauncher';
end;

function StateFile: String;
begin
  Result := InstallRoot + '\.inno\install-state.ini';
end;

function PreviousInstallDirectory(var Directory: String): Boolean;
begin
  #ifdef TestMode
  Result := RegQueryStringValue(HKCU,
    'Software\TouchDesignerChinese\InstallerTests\LegacyInstall',
    'InstallLocation', Directory);
  #else
  Result := RegQueryStringValue(HKLM64,
    'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#ProductId}_is1',
    'InstallLocation', Directory);
  #endif
end;

function ShortcutSlotAvailable(Path: String): Boolean;
begin
  { The path may be a user-created shortcut, including one with the same
    display name. Do not overwrite it or claim it for uninstall. }
  Path := ExpandConstant(Path);
  Result := not FileExists(Path) and not DirExists(Path);
end;



function BufferText(Buffer: String): String;
var
  Terminator: Integer;
begin
  Terminator := Pos(#0, Buffer);
  if Terminator > 0 then Result := Copy(Buffer, 1, Terminator - 1)
  else Result := Buffer;
end;

#include "install_policy.iss"

function ValidateDirectory(Directory: String): String;
var
  Message: String;
begin
  SetLength(Message, 1024);
  if CheckTargetEx(Directory, True, False, Message, 1024) then Result := ''
  else Result := BufferText(Message);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Error: String;
begin
  Result := True;
  if CurPageID <> wpSelectDir then Exit;
  Error := ValidateDirectory(WizardDirValue);
  Result := Error = '';
  if not Result then SuppressibleMsgBox(Error, mbError, MB_OK, IDOK);
end;

#include "migration.iss"
#include "association.iss"

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  PreviousDir, ExistingOwner: String;
  I: Integer;
  RegisteredHere: Boolean;
begin
  InstallWarnings := '';
  AssociationReady := True;
  LegacyReady := True;
  Result := ValidateDirectory(ExpandConstant('{app}'));
  if Result <> '' then Exit;
  RegisteredHere := False;
  if PreviousInstallDirectory(PreviousDir) then begin
    RegisteredHere := CompareText(RemoveBackslashUnlessRoot(PreviousDir),
      RemoveBackslashUnlessRoot(ExpandConstant('{app}'))) = 0;
    if not RegisteredHere then begin
      Result := '当前安装器一次只管理一个 TouchDesigner 目录。请先卸载旧目录中的中文补丁，再更换安装位置。';
      Exit;
    end;
  end;
  ExistingOwner := GetIniString('Install', 'Owner', '', StateFile);
  if (ExistingOwner <> '') and (ExistingOwner <> '{#ProductId}') then begin
    Result := 'ChineseLauncher 的安装记录属于另一安装器，已停止覆盖。';
    Exit;
  end;
  for I := 0 to GetArrayLength(PayloadNames) - 1 do
    if DirExists(InstallRoot + '\' + PayloadNames[I]) then begin
      Result := '安装文件位置被同名目录占用，未开始替换：' + PayloadNames[I];
      Exit;
    end;
  Result := ValidateFileAssociation;
  if Result <> '' then begin
    AddInstallWarning(Result);
    AssociationReady := False;
    Result := '';
  end;
  if (ExistingOwner = '') and RegisteredHere and IsRegisteredLegacyInstall then begin
    Result := EnsureInstallStopped(ExpandConstant('{app}'));
    if Result <> '' then Exit;
    try
      MigrateRegisteredLegacyInstall;
    except
      Result := GetExceptionMessage;
    end;
    Exit;
  end;
  if ExistingOwner = '' then begin
    { A fresh install may share this directory with user dictionaries, but it
      must never replace an existing file it cannot prove it owns. }
    if FileExists(StateFile) or
       FileExists(InstallRoot + '\.inno\support.dll') then begin
      Result := 'ChineseLauncher 已有未归属的安装文件，请先备份或移开后重试。';
      Exit;
    end;
    for I := 0 to GetArrayLength(PayloadNames) - 1 do
      if FileExists(InstallRoot + '\' + PayloadNames[I]) then begin
        Result := 'ChineseLauncher 已有旧版或未归属的汉化文件。已安装初版安装包的，请先卸载旧中文补丁；独立文件请先备份或移开：' + PayloadNames[I];
        Exit;
      end;
  end;
  Result := EnsureInstallStopped(ExpandConstant('{app}'));
end;

procedure BackupExistingPayload;
var
  I, Suffix: Integer;
  Source, Target, Base, Backup: String;
begin
  PreserveOwnedLegacyDictionary;
  Backup := '';
  for I := 0 to GetArrayLength(PayloadNames) - 1 do begin
    Source := InstallRoot + '\' + PayloadNames[I];
    if FileExists(Source) then begin
      if Backup = '' then begin
        Base := InstallRoot + '\.inno\backups\' + GetDateTimeString('yyyymmdd-hhnnss', '-', ':');
        Backup := Base;
        Suffix := 0;
        while DirExists(Backup) do begin
          Suffix := Suffix + 1;
          Backup := Base + '-' + IntToStr(Suffix);
        end;
      end;
      Target := Backup + '\' + PayloadNames[I];
      if not ForceDirectories(ExtractFileDir(Target)) or not CopyFile(Source, Target, True) or
        (GetSHA256OfFile(Source) <> GetSHA256OfFile(Target)) then
        RaiseException('无法完成升级前备份，未开始替换汉化文件：' + Source);
    end;
  end;
  if (Backup <> '') and FileExists(StateFile) then
    if not CopyFile(StateFile, Backup + '\install-state.ini', True) then
      RaiseException('无法备份旧安装记录，未开始替换汉化文件。');
  if Backup <> '' then Log('Pre-install recovery snapshot: ' + Backup);
end;

#include "cleanup.iss"

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then begin
    if EnsureInstallStopped(ExpandConstant('{app}')) <> '' then
      RaiseException('尚未安全关闭目标软件，未开始替换汉化文件。');
    BackupExistingPayload;
  end;
  if CurStep = ssPostInstall then begin
    if not SetIniString('Install', 'Owner', '{#ProductId}', StateFile) then
      RaiseException('文件已安装，但安装记录无法保存；请保留日志并重新运行安装器。');
    if LegacyRecovery <> '' then begin
      if not SetIniString('Install', 'LegacyRecovery', LegacyRecovery, StateFile) or
         not SetIniString('Migration', 'Status', 'Installed', LegacyRecovery + '\migration.ini') then
        RaiseException('新版已安装，但迁移记录未能保存；备份位于：' + LegacyRecovery);
    end;
    try
      if AssociationReady then InstallFileAssociation;
    except
      AddInstallWarning(GetExceptionMessage);
    end;
    try
      RemoveRetiredDictionary;
    except
      AddInstallWarning(GetExceptionMessage);
    end;
    try
      CleanupInstallerBackups;
    except
      AddInstallWarning(GetExceptionMessage);
    end;
    FinishInstallPolicy;
  end;
end;

procedure InitializeWizard;
begin
  WizardForm.WelcomeLabel1.Alignment := taLeftJustify;
  WizardForm.WelcomeLabel2.Alignment := taLeftJustify;
  WizardForm.FinishedHeadingLabel.Alignment := taLeftJustify;
  WizardForm.FinishedLabel.Alignment := taLeftJustify;
  WizardForm.WelcomeLabel1.Left := ScaleX(24);
  WizardForm.WelcomeLabel1.Width := WizardForm.WelcomePage.ClientWidth - ScaleX(48);
  WizardForm.WelcomeLabel2.Left := ScaleX(24);
  WizardForm.WelcomeLabel2.Width := WizardForm.WelcomePage.ClientWidth - ScaleX(48);
  WizardForm.FinishedHeadingLabel.Left := ScaleX(24);
  WizardForm.FinishedHeadingLabel.Width := WizardForm.FinishedPage.ClientWidth - ScaleX(48);
  WizardForm.FinishedLabel.Left := ScaleX(24);
  WizardForm.FinishedLabel.Width := WizardForm.FinishedPage.ClientWidth - ScaleX(48);
  InitPayload;
end;

function CheckUninstallTarget: Boolean;
var
  Message: String;
begin
  SetLength(Message, 1024);
  Result := CheckTargetUninstall(ExpandConstant('{app}'), False, Message, 1024);
  if not Result then SuppressibleMsgBox(BufferText(Message), mbError, MB_OK, IDOK);
end;

function InitializeUninstall: Boolean;
begin
  InitPayload;
  try
    Result := CheckUninstallTarget;
  finally
    UnloadDLL(InstallRoot + '\.inno\support.dll');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then begin
    try
      if not CheckUninstallTarget then RaiseException('请先正常关闭 TouchDesigner 后重试。');
    finally
      UnloadDLL(InstallRoot + '\.inno\support.dll');
    end;

    RestoreFileAssociation;
    CleanupInstallerBackups;
    DeleteOwnedFile(StateFile);
  end;
  if CurUninstallStep = usPostUninstall then begin
    { Inno removes the declared payload and its own uninstaller files.
      Remove only empty directories so user-added dictionaries survive. }
    RemoveDir(InstallRoot + '\translations');
    RemoveDir(InstallRoot + '\compatibility');
    RemoveDir(InstallRoot + '\.inno');
    RemoveDir(InstallRoot);
  end;
end;
