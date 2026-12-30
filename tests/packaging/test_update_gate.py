"""The update check: an earlier release, then the new installer over it (packaging/update_gate.py)."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packaging"))
import update_gate  # noqa: E402

VERSION = "0.2.0"


@pytest.fixture
def build(tmp_path):
    folder = tmp_path / "build"
    (folder / "_internal").mkdir(parents=True)
    (folder / "EasyAcross.exe").write_text("", encoding="utf-8")
    (folder / "_internal" / "new.dll").write_text("", encoding="utf-8")
    return folder


@pytest.fixture
def results(tmp_path):
    folder = tmp_path / "results"
    folder.mkdir()
    for step in update_gate.STEPS:
        (folder / f"{step}_code.txt").write_text("0\n", encoding="utf-8")
    (folder / "checks.txt").write_text("\n".join(update_gate.EXPECTED) + "\n", encoding="utf-8")
    (folder / "app_folder.txt").write_text("C:\\App\n", encoding="utf-8")
    (folder / "files.txt").write_text("C:\\App\\EasyAcross.exe\nC:\\App\\unins000.exe\nC:\\App\\_internal\\new.dll\n",
                                      encoding="utf-8")
    (folder / "version.txt").write_text(f"    DisplayVersion    REG_SZ    {VERSION}\n", encoding="utf-8")
    (folder / "start_menu.txt").write_text("EasyAcross.lnk\n", encoding="utf-8")
    (folder / "installed_apps.txt").write_text("    DisplayName    REG_SZ    EasyAcross\n", encoding="utf-8")
    (folder / "new_settings.json").write_text(json.dumps(update_gate.CHOICES), encoding="utf-8")
    return folder


def test_an_update_that_kept_everything_passes(results, build):
    report, passed = update_gate.verdict(results, build, VERSION)
    assert passed, report


@pytest.mark.parametrize("name, text", [
    ("install_code.txt", "1"),
    ("checks.txt", "\n".join(update_gate.EXPECTED).replace("key: kept", "key: gone")),
    ("checks.txt", "\n".join(update_gate.EXPECTED).replace("start: running", "start: not running")),
    ("version.txt", "    DisplayVersion    REG_SZ    0.1.0"),
    ("files.txt", "C:\\App\\_internal\\old.dll"),
    ("files.txt", "C:\\App\\EasyAcross.exe\nC:\\App\\RealtimeSubtitles.exe"),
    ("start_menu.txt", "EasyAcross.lnk\nRealtime Subtitles.lnk"),
    ("start_menu.txt", "Realtime Subtitles.lnk"),
    ("installed_apps.txt", "    DisplayName    REG_SZ    EasyAcross\n    DisplayName    REG_SZ    Realtime Subtitles"),
    ("checks.txt", "\n".join(update_gate.EXPECTED).replace("chosen models folder: removed", "chosen models folder: still there")),
    ("new_settings.json", "{}"),
])
def test_an_update_that_lost_something_fails(results, build, name, text):
    (results / name).write_text(text, encoding="utf-8")
    assert not update_gate.verdict(results, build, VERSION)[1]


def test_the_old_version_is_installed_first_and_the_new_one_over_it_before_any_uninstall():
    script = update_gate.script("old.exe", "new.exe")
    assert script.index("old.exe") < script.index("new.exe") < script.index("unins000.exe")


def test_the_update_sandbox_has_no_network(tmp_path):
    assert "<Networking>Disable</Networking>" in update_gate.config(tmp_path, tmp_path, tmp_path)


def test_the_old_app_is_open_under_its_old_name_and_the_new_one_starts_under_the_new_one():
    before, after = update_gate.script("old.exe", "new.exe").split("new.exe", 1)
    assert 'start "" "%APP%\\RealtimeSubtitles.exe"' in before and "EasyAcross.exe" not in before
    assert 'start "" "%APP%\\EasyAcross.exe"' in after


def test_an_update_from_a_version_with_the_new_name_is_checked_in_its_own_folder(results, build):
    old = "EasyAcross-Setup-0.3.0.exe"
    script = update_gate.script(old, "new.exe")
    assert 'set "APP=%LOCALAPPDATA%\\Programs\\EasyAcross"' in script and "RealtimeSubtitles.exe" not in script
    (results / "new_settings.json").write_text(json.dumps(update_gate.settings_before(old)), encoding="utf-8")
    report, passed = update_gate.verdict(results, build, VERSION, update_gate.save_folder(old))
    assert passed and r"save folder: {Documents}\EasyAcross" in report, report
    assert not update_gate.verdict(results, build, VERSION)[1]  # not the folder of the old name


def test_a_relative_folder_reaches_the_sandbox_as_a_full_path(tmp_path, monkeypatch):
    """The Sandbox starts with a relative one, but maps nothing and runs no script (found 2026-12-29)."""
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / "RealtimeSubtitles-Setup-0.2.0.exe").write_bytes(b"MZ")
    new = tmp_path / "new" / "EasyAcross-Setup-9.9.9.exe"
    new.parent.mkdir()
    new.write_bytes(b"MZ")
    seen = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["update_gate.py", "old"])
    monkeypatch.setattr(update_gate, "ROOT", tmp_path)
    monkeypatch.setattr("make_installer.version", lambda: "9.9.9")
    monkeypatch.setattr("make_installer.installer_path", lambda version: new)
    monkeypatch.setattr(update_gate.subprocess, "Popen", lambda command: seen.append(Path(command[1]).read_text(encoding="utf-8")))
    monkeypatch.setattr(update_gate, "wait_for", lambda path, seconds: False)
    assert update_gate.main() == 1 and f"<HostFolder>{tmp_path / 'old'}</HostFolder>" in seen[0]
