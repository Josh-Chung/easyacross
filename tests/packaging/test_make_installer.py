"""The per-user installer (packaging-and-release.md PK2, M6).

The script is read, never run here: compiling it is the build step, and
installing it is the clean-sandbox gate's job (PK5). These checks hold the
rules PK2 names to the script's own lines.
"""

import re
import tomllib
from pathlib import Path

import make_installer

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (ROOT / "packaging" / "realtime_subtitles.iss").read_text(encoding="utf-8")


def setup(directive: str) -> str:
    return re.search(rf"^{directive}=(.*)$", SCRIPT, re.MULTILINE).group(1).strip()


def test_the_version_is_the_project_s_own():
    assert make_installer.version() == tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def test_it_installs_for_this_user_only_and_asks_for_no_admin_rights():
    assert setup("PrivilegesRequired") == "lowest"
    assert setup("DefaultDirName").startswith("{autopf}\\")  # the user's own Programs folder in a per-user install


def test_setup_speaks_the_language_windows_shows_in_english_simplified_or_traditional_chinese():
    """As the app's Follow Windows: Windows' UI language if it is one of the three, else English (issue #5)."""
    languages = re.findall(r'^Name: "(\w+)"; MessagesFile: "compiler:([^"]+)"$', SCRIPT, re.MULTILINE)
    assert languages == [("en", "Default.isl"), ("zh_Hans", "Languages\\ChineseSimplified.isl"),
                         ("zh_Hant", "Languages\\ChineseTraditional.isl")]  # English first: no match falls back to it
    assert setup("LanguageDetectionMethod") == "uilanguage" and setup("ShowLanguageDialog") == "no"
    compiler = make_installer.find_compiler()
    if compiler is not None:  # each file ships with Inno Setup itself
        assert [name for _, name in languages if not (compiler.parent / name).is_file()] == []


def test_the_start_menu_entry_opens_the_app_with_no_console_window():
    entries = re.findall(r'^Name: "\{autoprograms\}\\([^"]+)"; Filename: "\{app\}\\([^"]+)"', SCRIPT, re.MULTILINE)
    assert entries == [("EasyAcross", "EasyAcross.exe")]


def test_the_whole_build_folder_is_installed():
    assert re.search(r'^Source: "\.\.\\build\\dist\\EasyAcross\\\*"; DestDir: "\{app\}"; Flags: .*recursesubdirs',
                     SCRIPT, re.MULTILINE)


def test_uninstalling_deletes_the_models_and_the_test_slice_and_nothing_else_of_the_user_s():
    code = SCRIPT.split("[Code]", 1)[1]
    updating, code = code.split("// The data folder, found as", 1)
    assert re.findall(r"DelTree\(([^;]+), True, True, True\);", code) == [
        "AddBackslash(DataRoot) + 'models'", "AddBackslash(DataRoot) + 'updates'",  # a downloaded installer
        "ExpandConstant('{app}\\') + ASIDE", "ExpandConstant('{app}\\') + REMOVE",  # left by an update stopped halfway
        "AddBackslash(DataRoot) + 'test-sets\\ascend-slice'"]
    assert re.findall(r"RemoveDir\(([^;]+)\);", code) == ["ExpandConstant('{app}')", "AddBackslash(DataRoot) + 'test-sets'"]  # only when empty
    # an update deletes only the program's own parts, by name, in its own folder
    assert {deleted.split(", True")[0] for deleted in re.findall(r"(?:DelTree|DeleteFile|RemoveDir)\((.+?)\);?(?:  //.*)?\n", updating)} == {
        "Place", "Folder + Found.Name", "AppFolder + ASIDE", "AppFolder + REMOVE", "ExpandConstant('{app}\\') + ASIDE",
        "ExpandConstant('{app}\\') + REMOVE"}
    # the data folder found as infra/paths.py finds it: RTS_DATA_DIR, or the user's local app data
    assert "Trim(GetEnv('RTS_DATA_DIR'))" in code and "ExpandConstant('{localappdata}\\RealtimeSubtitles')" in code
    assert "[UninstallDelete]" not in SCRIPT 
    assert not re.search(r"\{(userappdata|appdata|userdocs|mydocs)\}", SCRIPT)  # settings and the save folder stay


def test_an_update_deletes_the_old_programs_and_the_old_start_menu_entry_and_nothing_else():
    """By exact name, never by a pattern (docs/rename-easyacross.md F4)."""
    section = SCRIPT.split("[InstallDelete]", 1)[1].split("\n[", 1)[0]
    entries = [line for line in section.splitlines() if line.strip() and not line.startswith(";")]
    assert entries == [r'Type: files; Name: "{app}\RealtimeSubtitles.exe"', r'Type: files; Name: "{app}\RealtimeSubtitles-cli.exe"',
                       r'Type: files; Name: "{autoprograms}\Realtime Subtitles.lnk"']


def test_windows_shows_the_new_name():
    assert setup("AppName") == setup("UninstallDisplayName") == "EasyAcross"
    assert setup("DefaultDirName") == r"{autopf}\EasyAcross" and setup("UninstallDisplayIcon") == r"{app}\EasyAcross.exe"
    assert r'Filename: "{app}\EasyAcross.exe"; Description: "{cm:LaunchProgram,EasyAcross}"' in SCRIPT


def test_uninstalling_has_the_app_remove_its_models_from_a_folder_the_user_chose():
    """PK2 and issue #2's F14: before the program goes, since only it can read the settings and name its own files."""
    run = SCRIPT.split("[UninstallRun]", 1)[1].split("[Code]", 1)[0]
    assert r'Filename: "{app}\EasyAcross-cli.exe"; Parameters: "--remove-models"; Flags: runhidden' in run
    # the earlier version's step, kept in the uninstall log, names a program that is gone: one ID, so only the newest runs
    assert re.findall(r'RunOnceId: "([^"]+)"', run) == ["RemoveModels"]


def test_a_build_folder_missing_a_program_or_the_notices_is_named(tmp_path):
    (tmp_path / "EasyAcross.exe").write_bytes(b"MZ")
    assert make_installer.missing(tmp_path) == ["EasyAcross-cli.exe", "THIRD-PARTY-NOTICES.txt"]


def test_the_compiler_is_found_on_path_first_then_in_the_per_user_install(tmp_path):
    installed = tmp_path / "Programs" / "Inno Setup 7" / "ISCC.exe"
    installed.parent.mkdir(parents=True)
    installed.write_bytes(b"MZ")
    env = {"LOCALAPPDATA": str(tmp_path)}
    assert make_installer.find_compiler(env, which=lambda name: "C:\\Tools\\ISCC.exe") == Path("C:\\Tools\\ISCC.exe")
    assert make_installer.find_compiler(env, which=lambda name: None) == installed
    assert make_installer.find_compiler({"LOCALAPPDATA": str(tmp_path / "none")}, which=lambda name: None) is None


def test_the_compiler_is_given_the_version_and_the_script():
    command = make_installer.command(Path("ISCC.exe"), "1.2.3")
    assert command == ["ISCC.exe", "/DAppVersion=1.2.3", str(ROOT / "packaging" / "realtime_subtitles.iss")]
    assert make_installer.installer_path("1.2.3") == ROOT / "build" / "installer" / "EasyAcross-Setup-1.2.3.exe"
    assert setup("SetupIconFile") == "..\\build\\work\\realtime_subtitles\\EasyAcross.ico"  # where the spec writes it
    assert setup("ChangesAssociations") == "yes"  # else the taskbar keeps an older version's icon
    assert setup("OutputBaseFilename") == "EasyAcross-Setup-{#AppVersion}" and setup("OutputDir") == "..\\build\\installer"
