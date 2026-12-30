; The per-user installer for EasyAcross (packaging-and-release.md PK2).
;
; Build it with packaging/make_installer.py after the one-folder build: it
; passes the version and finds Inno Setup's compiler. Every directive below
; was read from Inno Setup 7.1.1's own help file and examples (2026-12-12).
;
; It installs into the user's own Programs folder with no admin rights, adds
; a Start menu entry for the app (the windowed EasyAcross.exe), and
; ships an uninstaller. Uninstalling removes the program, its entry in this
; user's startup apps (docs/review-reminder.md F5), its downloaded models and the test slice Test my PC downloaded; the save folder, the
; user's settings and PC-test recordings stay: they are the user's. In a
; folder the user chose for the models, the app removes its own files by name.
;
; The app updates itself by running this installer with /REOPEN="<its own exe>" (docs/app-updates.md F5). It then
; waits for the app to close, moves the old program aside, installs, puts the old one back if anything fails, and
; opens the app again either way. Every version from 0.6.0 on must keep that: going back runs an older installer.
;
; The installer is unsigned (PK6): the friends' README shows the SmartScreen
; steps.

#ifndef AppVersion
  #error Build with packaging/make_installer.py, which passes the version (/DAppVersion=...)
#endif

[Setup]
; Fixed for good: later versions find and replace this install by it. It keeps the tool's old name
; (docs/rename-easyacross.md F5), and an update stays in the folder the earlier version is in.
AppId=RealtimeSubtitles-c22f767b-eb27-43df-ae92-05e4c2becd3b
AppName=EasyAcross
AppVersion={#AppVersion}
AppPublisher=Josh-Chung
AppPublisherURL=https://github.com/Josh-Chung/easyacross
PrivilegesRequired=lowest
DefaultDirName={autopf}\EasyAcross
DisableProgramGroupPage=yes
UninstallDisplayName=EasyAcross
UninstallDisplayIcon={app}\EasyAcross.exe
WizardStyle=modern dynamic
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; The app's mark, drawn by the build (packaging/make_icon.py); without it, the installer shows Inno Setup's own
SetupIconFile=..\build\work\realtime_subtitles\EasyAcross.ico
; Tells Windows at the end that icons have changed. Until 0.5.0 the program had PyInstaller's icon, and the taskbar
; went on showing that one for later versions; after this message, the app's next start has its own (Josh's PC, 2026-12-31)
ChangesAssociations=yes
OutputDir=..\build\installer
OutputBaseFilename=EasyAcross-Setup-{#AppVersion}
; Setup speaks Windows' UI language (GetUserDefaultUILanguage, as the app's Follow Windows) when it is
; one of the three below, and English otherwise -- the first listed -- without asking (issue #5).
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=no

[Languages]
; Inno Setup's own message files, from its install (Inno Setup License, docs/third-party-licenses.md).
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "zh_Hans"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "zh_Hant"; MessagesFile: "compiler:Languages\ChineseTraditional.isl"

[InstallDelete]
; what 0.1.0 and 0.2.0 installed under the tool's old name, each by its exact name
Type: files; Name: "{app}\RealtimeSubtitles.exe"
Type: files; Name: "{app}\RealtimeSubtitles-cli.exe"
Type: files; Name: "{autoprograms}\Realtime Subtitles.lnk"

[Files]
Source: "..\build\dist\EasyAcross\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\EasyAcross"; Filename: "{app}\EasyAcross.exe"

[Run]
Filename: "{app}\EasyAcross.exe"; Description: "{cm:LaunchProgram,EasyAcross}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; while the program is still there: only it knows the folder chosen in the settings, and which files are its own.
; An updated install also holds the old name's step; it shares this RunOnceId, so only the newest runs
Filename: "{app}\EasyAcross-cli.exe"; Parameters: "--remove-models"; Flags: runhidden; RunOnceId: "RemoveModels"

[Code]
const
  ASIDE = '_before_update';  // the program's files as they were, while an update runs
  REMOVE = '_remove';        // the same, once they are no longer needed
  WAIT_MS = 30000;
  SYNCHRONIZE = $100000;

var
  AppFolder: String;
  MovedAside, Installed: Boolean;

function OpenEventW(Access: DWORD; Inherit: BOOL; Name: String): THandle; external 'OpenEventW@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): BOOL; external 'CloseHandle@kernel32.dll stdcall';

function ProgramToReopen: String;
begin
  Result := ExpandConstant('{param:REOPEN|}');
end;

function AppIsOpen: Boolean;
var
  Handle: THandle;
begin
  Handle := OpenEventW(SYNCHRONIZE, False, 'Local\EasyAcross-one-copy');  // app/one_copy.py's
  Result := Handle <> 0;
  if Result then
    CloseHandle(Handle);
end;

// _internal comes first: it cannot be moved while any copy of the program still runs, a command one too
function ProgramPart(Number: Integer): String;
begin
  case Number of
    0: Result := '_internal';
    1: Result := 'EasyAcross.exe';
    2: Result := 'EasyAcross-cli.exe';
    3: Result := 'THIRD-PARTY-NOTICES.txt';
  end;
end;

function PartIsThere(Path: String): Boolean;
begin
  Result := FileExists(Path) or DirExists(Path);
end;

procedure PutBack;
var
  Number: Integer;
  Kept, Place: String;
begin
  for Number := 0 to 3 do
  begin
    Kept := AppFolder + ASIDE + '\' + ProgramPart(Number);
    Place := AppFolder + ProgramPart(Number);
    if PartIsThere(Kept) then
    begin
      if DirExists(Place) then
        DelTree(Place, True, True, True)
      else
        DeleteFile(Place);
      if not RenameFile(Kept, Place) then
        Log('Could not put back ' + Place);
    end;
  end;
  RemoveDir(AppFolder + ASIDE);  // only when empty: what could not be put back is never deleted
end;

function MoveAside: Boolean;
var
  Number: Integer;
begin
  Result := ForceDirectories(AppFolder + ASIDE);
  for Number := 0 to 3 do
    if Result and PartIsThere(AppFolder + ProgramPart(Number)) then
      Result := RenameFile(AppFolder + ProgramPart(Number), AppFolder + ASIDE + '\' + ProgramPart(Number));
end;

// What a Setup that was killed left of the file it was writing: is-<letters>.tmp, in the program's own folder
procedure ClearHalfWritten(Folder: String);
var
  Found: TFindRec;
begin
  if FindFirst(Folder + 'is-*.tmp', Found) then
  try
    repeat
      DeleteFile(Folder + Found.Name);
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Waited: Integer;
begin
  Result := '';
  AppFolder := AddBackslash(ExpandConstant('{app}'));
  if ProgramToReopen = '' then
  begin
    // by hand, after an update that was stopped halfway: the old program whole again, then the new one over it
    if DirExists(AppFolder + ASIDE) then
    begin
      PutBack;
      MovedAside := MoveAside;  // refused while the app is open; Setup then closes it and writes over its files
      if not MovedAside then
        PutBack;
    end;
    exit;
  end;
  if CompareText(AppFolder, ExtractFilePath(ProgramToReopen)) <> 0 then
  begin
    Result := 'EasyAcross is installed in another folder.';
    exit;
  end;
  Waited := 0;
  while AppIsOpen and (Waited < WAIT_MS) do
  begin
    Sleep(200);
    Waited := Waited + 200;
  end;
  DelTree(AppFolder + REMOVE, True, True, True);
  ClearHalfWritten(AppFolder);
  if DirExists(AppFolder + ASIDE) then
    PutBack;  // an update that was stopped halfway, by a power cut for example
  Waited := 0;
  repeat  // the app's last files are let go a moment after its event
    MovedAside := MoveAside;
    if not MovedAside then
    begin
      PutBack;
      Sleep(500);
      Waited := Waited + 500;
    end;
  until MovedAside or (Waited >= 5000);
  if not MovedAside then
    Result := 'EasyAcross is still open.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep <> ssPostInstall then
    exit;
  Installed := True;
  if ProgramToReopen = '' then
  begin
    // what a halfway update left and could not be put back
    DelTree(ExpandConstant('{app}\') + ASIDE, True, True, True);
    DelTree(ExpandConstant('{app}\') + REMOVE, True, True, True);
    ClearHalfWritten(ExpandConstant('{app}\'));
  end;
end;

// Runs at Setup's end whatever happened, when it could not even begin too
procedure DeinitializeSetup;
var
  Code: Integer;
begin
  if MovedAside then
    if Installed then
    begin
      if RenameFile(AppFolder + ASIDE, AppFolder + REMOVE) then
        DelTree(AppFolder + REMOVE, True, True, True);
    end
    else
      PutBack;
  if ProgramToReopen <> '' then
    Exec(ProgramToReopen, '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

// The data folder, found as src/realtime_subtitles/infra/paths.py finds it:
// RTS_DATA_DIR when it holds a folder, else the user's local app data. An
// empty RTS_DATA_DIR must never turn into the drive's root.
function DataRoot: String;
begin
  Result := Trim(GetEnv('RTS_DATA_DIR'));
  if Result = '' then
    Result := ExpandConstant('{localappdata}\RealtimeSubtitles');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    // the name infra/windows_startup.py gives it; there only if the user turned it on
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'EasyAcross');
    DelTree(AddBackslash(DataRoot) + 'models', True, True, True);
    DelTree(AddBackslash(DataRoot) + 'updates', True, True, True);  // a downloaded installer
    DelTree(ExpandConstant('{app}\') + ASIDE, True, True, True);
    DelTree(ExpandConstant('{app}\') + REMOVE, True, True, True);
    RemoveDir(ExpandConstant('{app}'));
    // only the slice Test my PC fetched; test-sets goes too, but only if nothing else is in it
    DelTree(AddBackslash(DataRoot) + 'test-sets\ascend-slice', True, True, True);
    RemoveDir(AddBackslash(DataRoot) + 'test-sets');
  end;
end;
