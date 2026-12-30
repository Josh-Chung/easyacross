"""Update an earlier release in a clean Windows Sandbox, as a friend does: the new installer over the old version.

    .venv/Scripts/python packaging/update_gate.py <folder with the earlier installer>

The Sandbox has no network. The script installs the earlier release, gives it
a user's settings, a key in Credential Manager (a made-up one) and a speech
model's folder, and starts it. Then the new installer runs while the old app
is still open: the guide says to quit it first, and not everyone will. The
check passes when the new version is the one registered, no file of the old
program is left, the settings and the key are still there, the new app starts
and stays open, and uninstalling removes the program and the models but
keeps the settings. An entry that starts the app with Windows is there before
the update, stays through it, and is gone after uninstalling
(docs/review-reminder.md F5).

Version 0.3.0 and later: the same check over EasyAcross itself.
Versions 0.1.0 and 0.2.0 were called Realtime Subtitles (docs/rename-easyacross.md):
after the update there is one Start menu entry and one installed app, both
EasyAcross, and the save folder is still the one of that time. The user also
keeps the models in a folder of their own, where uninstalling removes the
app's file and leaves theirs.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from sandbox_gate import SANDBOX_INSTALLER, SANDBOX_RESULTS, RUN_SCRIPT, UNINSTALL_KEY, _logon, _mapped, record_exit_code, \
    wait_for, wait_for_sandbox_to_close

ROOT = Path(__file__).resolve().parents[1]
RUN, ENTRY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run", "EasyAcross"  # infra/windows_startup.py's
OLD_FOLDER = r"C:\OldInstaller"
TIMEOUT_SECONDS = 900
# Until the old app has its window. Before that Windows cannot ask it to close, and any version's installer stops,
# with the old app whole: at 15 s, 0.5.0's own installer did too; at 45 s none did (2026-12-30)
OPEN_SECONDS = 45
# as version 0.1.0 wrote it: only what the user changed, with no version in the file
CHOICES = {"window": {"theme": "light_glass", "font_size": 28}, "hotkeys": {"start_stop_session": "Ctrl+Alt+Shift+S"},
           "transcript": {"enabled": True}, "speech_models": {"folder": r"C:\ChosenModels"}}
# what 0.2.0 adds to the file of someone who had 0.1.0 (infra/settings.py)
SINCE_0_2_0 = {"languages": {"translate_into": "zh-Hans", "second": "en", "pc_audio": "en_zh", "microphone": "en_zh"},
               "settings_file": {"version": 2}}
OLD_APP, NEW_APP = "RealtimeSubtitles", "EasyAcross"  # the program's name before 0.3.0, and since
OLD_NAME = "Realtime Subtitles"
# what 0.3.0 writes for someone new to the app: the save folder's default is EasyAcross's by then
SINCE_0_3_0 = {**SINCE_0_2_0, "settings_file": {"version": 3}}
SAVE_FOLDER = r"{Documents}\Realtime Subtitles"  # the default of that time; nothing in the file says it


def renamed(old: str) -> bool:
    """Whether this installer is from before the new name."""
    return not old.startswith(NEW_APP)


def save_folder(old: str) -> str:
    return SAVE_FOLDER if renamed(old) else rf"{{Documents}}\{NEW_APP}"


def settings_before(old: str) -> dict:
    """The settings file someone with this version has."""
    if old.endswith("-0.1.0.exe"):
        return CHOICES
    return {**CHOICES, **(SINCE_0_2_0 if renamed(old) else SINCE_0_3_0)}


KEY_ENTRY = "RealtimeSubtitles:microsoft"  # translation/keys.py's name for it
STEPS = ("old_install", "install", "uninstall")
EXPECTED = ("app after the start: running", "key: kept", "old model after the update: kept", "program: removed",
            "startup entry after the update: kept", "startup entry: removed",
            "models: removed", "chosen models folder: removed", "the user's file beside the models: kept", "settings: kept")


def config(old: Path, new: Path, results: Path) -> str:
    return ("<Configuration>\n  <Networking>Disable</Networking>\n  <AudioInput>Disable</AudioInput>\n  <MappedFolders>\n"
            + _mapped(old, OLD_FOLDER, True) + _mapped(new, SANDBOX_INSTALLER, True) + _mapped(results, SANDBOX_RESULTS, False)
            + "  </MappedFolders>\n" + _logon() + "</Configuration>\n")


def _install(folder: str, installer: str, step: str) -> str:
    return (f'"{folder}\\{installer}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG="%R%\\{step}.log"\n'
            + record_exit_code(rf"%R%\{step}_code.txt") + "\n")


def _pause(seconds: int) -> str:
    return f"ping -n {seconds + 1} 127.0.0.1 > nul\n"


def _check(test: str, label: str, yes: str, no: str) -> str:
    return f"{test} (>> %R%\\checks.txt echo {label}: {yes}) else (>> %R%\\checks.txt echo {label}: {no})\n"


def _running(label: str, app: str) -> str:
    find = f'tasklist /FI "IMAGENAME eq {app}.exe" | find "{app}" > nul\n'
    return find + _check("if not errorlevel 1", label, "running", "not running")


def _startup(label: str, yes: str, no: str) -> str:
    return f'reg query "{RUN}" /v {ENTRY} > nul 2>&1\n' + _check("if not errorlevel 1", label, yes, no)


def script(old: str, new: str) -> str:
    """What the Sandbox runs at logon."""
    from realtime_subtitles.recognition import models as model_list

    models = r"%LOCALAPPDATA%\RealtimeSubtitles\models"
    old_app, folder = (OLD_APP, OLD_NAME) if renamed(old) else (NEW_APP, NEW_APP)
    chosen, spec = CHOICES["speech_models"]["folder"], model_list.load_model_spec()
    chosen_model = f"{chosen}\\{spec.key}"
    chosen_file = f"{chosen_model}\\{model_list.installed_files(spec)[0].name}"
    return (
        "@echo off\n"
        "rem Written by packaging/update_gate.py; runs inside Windows Sandbox.\n"
        f'set "R={SANDBOX_RESULTS}"\n'
        f'set "APP=%LOCALAPPDATA%\\Programs\\{folder}"\n'
        + _install(OLD_FOLDER, old, "old_install")
        + 'mkdir "%APPDATA%\\RealtimeSubtitles"\n'
        'copy /y "%R%\\old_settings.json" "%APPDATA%\\RealtimeSubtitles\\settings.json" > nul\n'
        f"cmdkey /generic:{KEY_ENTRY} /user:microsoft /pass:made-up-for-this-check > nul\n"
        f'mkdir "{models}\\x-asr-zh-en-480ms"\n'
        f'> "{models}\\x-asr-zh-en-480ms\\encoder.onnx" echo a stand-in\n'
        f'mkdir "{chosen_model}"\n'
        f'> "{chosen_file}" echo a stand-in\n'
        f'> "{chosen}\\mine.txt" echo the user\'s file\n'
        f'reg add "{RUN}" /v {ENTRY} /t REG_SZ /d made-up-for-this-check /f > nul\n'
        f'start "" "%APP%\\{old_app}.exe"\n'
        + _pause(OPEN_SECONDS) + _running("old app before the update", old_app)
        + _install(SANDBOX_INSTALLER, new, "install")
        + _running("app right after the update", NEW_APP)
        + f'reg query "{UNINSTALL_KEY}" /v DisplayVersion > %R%\\version.txt 2>&1\n'
        'dir /s /b /a-d "%APP%" > %R%\\files.txt\n'
        '> %R%\\app_folder.txt echo %APP%\n'
        'dir /b "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\*.lnk" > %R%\\start_menu.txt\n'
        r'reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall" /s /v DisplayName > %R%\installed_apps.txt' "\n"
        f"taskkill /f /im {NEW_APP}.exe > nul 2>&1\n"
        f'start "" "%APP%\\{NEW_APP}.exe"\n'
        + _pause(20) + _running("app after the start", NEW_APP)
        + f"taskkill /f /im {NEW_APP}.exe > nul 2>&1\n"
        'copy /y "%APPDATA%\\RealtimeSubtitles\\settings.json" "%R%\\new_settings.json" > nul\n'
        f'cmdkey /list | find "{KEY_ENTRY}" > nul\n' + _check("if not errorlevel 1", "key", "kept", "gone")
        + _check(f'if exist "{models}\\x-asr-zh-en-480ms\\encoder.onnx"', "old model after the update", "kept", "gone")
        + _startup("startup entry after the update", "kept", "gone")
        + _pause(3)
        + '"%APP%\\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG="%R%\\uninstall.log"\n'
        + record_exit_code(r"%R%\uninstall_code.txt") + "\n"
        + _pause(20)
        + _check('if exist "%APP%"', "program", "still there", "removed")
        + _startup("startup entry", "still there", "removed")
        + _check(f'if exist "{models}"', "models", "still there", "removed")
        + _check(f'if exist "{chosen_model}"', "chosen models folder", "still there", "removed")
        + _check(f'if exist "{chosen}\\mine.txt"', "the user's file beside the models", "kept", "gone")
        + _check('if exist "%APPDATA%\\RealtimeSubtitles\\settings.json"', "settings", "kept", "gone")
        + "> %R%\\done.txt echo done\n"
        "shutdown /s /t 0\n")


def leftovers(installed: str, app_folder: str, build: Path) -> list[str]:
    """Files of the installed program that the new build does not have: the old version's. The uninstaller's own aside."""
    ours = {str(path.relative_to(build)).lower() for path in build.rglob("*") if path.is_file()}
    there = [line.strip()[len(app_folder.strip()) + 1:] for line in installed.splitlines() if line.strip()]
    return [name for name in there if name.lower() not in ours and not name.lower().startswith("unins000.")]


def named(listing: str) -> list[str]:
    """The lines of a listing that name this app, under either name, without what surrounds the name."""
    names = [line.split("REG_SZ")[-1].strip().removesuffix(".lnk") for line in listing.splitlines()]
    return [name for name in names if name in (NEW_APP, OLD_NAME)]


def verdict(results: Path, build: Path, version: str, folder: str = SAVE_FOLDER) -> tuple[str, bool]:
    from realtime_subtitles.infra.settings import load_settings

    def read(name: str) -> str:
        path = results / name
        return path.read_text(encoding="utf-8", errors="replace").strip() if path.is_file() else "(none)"

    codes = {step: read(f"{step}_code.txt") for step in STEPS}
    checks = read("checks.txt").splitlines()
    left = leftovers(read("files.txt"), read("app_folder.txt"), build)
    settings = load_settings(results / "new_settings.json")
    kept = all(settings[section][key] == value for section, values in CHOICES.items() for key, value in values.items())
    languages = settings["languages"]
    as_before = (languages["translate_into"], languages["second"], languages["pc_audio"]) == ("zh-Hans", "en", "en_zh")
    start_menu, installed = named(read("start_menu.txt")), named(read("installed_apps.txt"))
    one_app = start_menu == installed == [NEW_APP]
    same_folder = settings["save_folder"]["path"] == folder
    registered = version in read("version.txt").split()
    passed = (all(code == "0" for code in codes.values()) and set(EXPECTED) <= set(checks) and registered and not left
              and (results / "new_settings.json").is_file() and kept and as_before and one_app and same_folder)
    return "\n".join([*(f"{step}: exit code {code}" for step, code in codes.items()), *checks,
                      f"registered version is {version}: {'yes' if registered else 'no'}",
                      f"files left from the old version: {len(left)} {left[:12]}",
                      f"the user's choices in the settings: {'kept' if kept else 'changed'}",
                      f"languages as before, Chinese and English: {'yes' if as_before else 'no'}",
                      f"Start menu entries: {start_menu}; installed apps: {installed}",
                      f"save folder: {settings['save_folder']['path']}"]), passed


def main() -> int:
    import make_installer

    found = sorted(Path(sys.argv[1]).resolve().glob("*-Setup-*.exe")) if len(sys.argv) == 2 else []
    version = make_installer.version()
    new = make_installer.installer_path(version)
    if len(found) != 1 or found[0].name == new.name or not new.is_file():
        print("Name a folder that holds one earlier installer, and build the new one first (packaging/make_installer.py)")
        return 1
    results = ROOT / ".tmp" / "sandbox-gate-update"
    shutil.rmtree(results, ignore_errors=True)
    results.mkdir(parents=True)
    before = settings_before(found[0].name)
    (results / "old_settings.json").write_text(json.dumps(before, indent=2), encoding="utf-8")
    (results / RUN_SCRIPT).write_text(script(found[0].name, new.name), encoding="ascii", newline="\r\n")
    wsb = results / "update.wsb"
    wsb.write_text(config(found[0].parent, new.parent, results), encoding="utf-8")
    subprocess.Popen(["WindowsSandbox.exe", str(wsb)])
    print(f"Windows Sandbox started: {found[0].name}, then {new.name} over it ...", flush=True)
    if not wait_for(results / "done.txt", TIMEOUT_SECONDS):
        print(f"Timed out after {TIMEOUT_SECONDS} s; see {results}")
        return 1
    report, passed = verdict(results, make_installer.BUILD, version, save_folder(found[0].name))
    print(report + "\n" + wait_for_sandbox_to_close() + f"\nupdate check: {'passed' if passed else 'FAILED'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
