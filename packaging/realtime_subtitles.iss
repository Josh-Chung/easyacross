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
    // only the slice Test my PC fetched; test-sets goes too, but only if nothing else is in it
    DelTree(AddBackslash(DataRoot) + 'test-sets\ascend-slice', True, True, True);
    RemoveDir(AddBackslash(DataRoot) + 'test-sets');
  end;
end;
