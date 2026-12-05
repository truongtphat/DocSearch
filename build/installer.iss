; DocSearch installer (M6-T10). Compile with Inno Setup 6 through scripts/installer.ps1.
; Paths are relative to this file. Needs dist\DocSearch (scripts/build.ps1, M6-T09).
;
; Per-user install (PrivilegesRequired=lowest): no administrator rights are needed for the files,
; the shortcuts, the sign-in entry or the nightly task. The outbound-block firewall rules need
; administrator rights: they are added and removed in one elevated command (ShellExec "runas"
; in [Code]). Declining the prompt does not fail the install; the final page says the rules were
; not added.
; The nightly task uses the names of platform/scheduler.py (TASK_NAME, "index --scheduled") and the
; CLI program of docs/decisions.md D-058 (docsearch-cli.exe).

#define MyAppName "DocSearch"
#define MyAppVersion "0.1.0"
#define MyAppExe "DocSearch.exe"
#define MyCliExe "docsearch-cli.exe"
#define TaskName "DocSearch nightly check"
#define FirewallRuleGui "DocSearch block outbound"
#define FirewallRuleCli "DocSearch block outbound (CLI)"
#define NightlyTime "02:00"

[Setup]
AppId={{6F1C2B7E-3D4A-4B8E-9C21-5A7D0E9F4B10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=DocSearch project
DefaultDirName={autopf}\DocSearch
DefaultGroupName=DocSearch
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=DocSearch-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExe}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
Name: "autostart"; Description: "Start DocSearch in the tray when I sign in"; GroupDescription: "Start-up:"; Flags: unchecked
Name: "nightly"; Description: "Check for new files every night (at {#NightlyTime})"; GroupDescription: "Start-up:"; Flags: unchecked

[Files]
Source: "..\dist\DocSearch\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DocSearch"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\Uninstall DocSearch"; Filename: "{uninstallexe}"
Name: "{userdesktop}\DocSearch"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
; Sign-in entry: the desktop program with --tray. Removed on uninstall.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "DocSearch"; ValueData: """{app}\{#MyAppExe}"" --tray"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Start DocSearch"; Flags: nowait postinstall skipifsilent

[Code]
const
  NightlyTaskName = '{#TaskName}';
  FirewallGui = '{#FirewallRuleGui}';
  FirewallCli = '{#FirewallRuleCli}';
  ConfigFileName = 'config.toml';

var
  FirewallNotAdded: Boolean;
  NightlyNotCreated: Boolean;

function AppExe(): String;
begin
  Result := ExpandConstant('{app}\{#MyAppExe}');
end;

function CliExe(): String;
begin
  Result := ExpandConstant('{app}\{#MyCliExe}');
end;

// Runs a program with no window and waits for it. Returns its exit code, or -1 when it did not start.
function RunHidden(const Program_, Params: String): Integer;
var
  ResultCode: Integer;
begin
  if Exec(Program_, Params, '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Result := ResultCode
  else
    Result := -1;
end;

// The nightly task runs the CLI program with the argv of TaskScheduler.register (platform/scheduler.py):
// "<cli>" index --scheduled. schtasks reads its /TR value as a command line, so the inner quotes are \".
function NightlyParams(): String;
begin
  Result := '/Create /SC DAILY /ST {#NightlyTime} /TN "' + NightlyTaskName + '" /TR "\"' + CliExe() + '\" index --scheduled" /F';
end;

function DeleteNightlyTask(): Integer;
begin
  Result := RunHidden(ExpandConstant('{sys}\schtasks.exe'), '/Delete /TN "' + NightlyTaskName + '" /F');
end;

// Adds both outbound-block rules in one elevated command, replacing older rules with the same names.
// Returns True only when the elevated command ran and both rules were added. ShellExec returns False
// when the user declines the elevation prompt.
function AddFirewallRulesElevated(): Boolean;
var
  Command, Dels, Adds: String;
  ResultCode: Integer;
begin
  Dels := 'netsh advfirewall firewall delete rule name="' + FirewallGui + '" & '
        + 'netsh advfirewall firewall delete rule name="' + FirewallCli + '"';
  Adds := 'netsh advfirewall firewall add rule name="' + FirewallGui + '" dir=out action=block program="' + AppExe() + '" enable=yes profile=any && '
        + 'netsh advfirewall firewall add rule name="' + FirewallCli + '" dir=out action=block program="' + CliExe() + '" enable=yes profile=any';
  Command := '/S /C "(' + Dels + ') >nul 2>&1 & ' + Adds + '"';
  Result := ShellExec('runas', ExpandConstant('{sys}\cmd.exe'), Command, '', SW_HIDE, ewWaitUntilTerminated, ResultCode)
    and (ResultCode = 0);
end;

// Removes both rules in one elevated command. Returns False when the prompt was declined or the command did not start.
function RemoveFirewallRulesElevated(): Boolean;
var
  Command: String;
  ResultCode: Integer;
begin
  Command := '/S /C "netsh advfirewall firewall delete rule name="' + FirewallGui + '" & '
           + 'netsh advfirewall firewall delete rule name="' + FirewallCli + '""';
  Result := ShellExec('runas', ExpandConstant('{sys}\cmd.exe'), Command, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

// Deletes everything in the data folder (%LOCALAPPDATA%\DocSearch) except config.toml, so the
// user's settings are kept. Originals are never in this folder and are never touched.
procedure DeleteDataExceptConfig(const Dir: String);
var
  FindRec: TFindRec;
  Path: String;
begin
  if not FindFirst(Dir + '\*', FindRec) then
    Exit;
  try
    repeat
      if (FindRec.Name <> '.') and (FindRec.Name <> '..') then
      begin
        Path := Dir + '\' + FindRec.Name;
        if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then
          DelTree(Path, True, True, True)
        else if CompareText(FindRec.Name, ConfigFileName) <> 0 then
          DeleteFile(Path);
      end;
    until not FindNext(FindRec);
  finally
    FindClose(FindRec);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep <> ssPostInstall then
    Exit;
  NightlyNotCreated := False;
  if WizardIsTaskSelected('nightly') then
    NightlyNotCreated := RunHidden(ExpandConstant('{sys}\schtasks.exe'), NightlyParams()) <> 0;
  FirewallNotAdded := not AddFirewallRulesElevated();
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Notes: String;
begin
  if CurPageID <> wpFinished then
    Exit;
  Notes := '';
  if FirewallNotAdded then
    Notes := Notes + #13#10 + 'The outbound-block firewall rules were NOT added (administrator approval was not given). Install again and approve the prompt to add them.';
  if NightlyNotCreated then
    Notes := Notes + #13#10 + 'The nightly check task could not be created. It can be set up later in the settings.';
  if Notes <> '' then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + Notes;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Answer: Integer;
begin
  case CurUninstallStep of
    usUninstall:
      begin
        // The nightly task and the firewall rules go first. A missing task is not an error.
        DeleteNightlyTask();
        if not RemoveFirewallRulesElevated() then
          MsgBox('The firewall rules could not be removed (administrator approval was not given). Remove the rules "' + FirewallGui + '" and "' + FirewallCli + '" in Windows Defender Firewall.', mbInformation, MB_OK);
      end;
    usPostUninstall:
      begin
        // Default answer is No: the index and the searchable copies are kept unless the user says Yes.
        Answer := MsgBox('Also delete your search index and searchable copies?' + #13#10 + #13#10
          + 'Your original files are never deleted. Your settings (config.toml) are kept.',
          mbConfirmation, MB_YESNO or MB_DEFBUTTON2);
        if Answer = IDYES then
          DeleteDataExceptConfig(ExpandConstant('{localappdata}\DocSearch'));
      end;
  end;
end;
