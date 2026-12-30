"""Starting with Windows, over registry keys of the test's own: never the user's startup list (docs/review-reminder.md F5)."""

import os
import re
import winreg
from pathlib import Path

import pytest

from realtime_subtitles.infra import windows_startup
from realtime_subtitles.infra.windows_startup import ENTRY, WindowsStartup

PROGRAM = Path(r"C:\Users\someone\AppData\Local\Programs\EasyAcross\EasyAcross.exe")


@pytest.fixture
def keys():
    root = rf"Software\EasyAcross-test-{os.getpid()}"
    yield root + r"\Run", root + r"\Approved"
    for path in (root + r"\Run", root + r"\Approved", root):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except FileNotFoundError:
            pass


def write(path, value, kind):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        winreg.SetValueEx(key, ENTRY, 0, kind, value)


def test_on_enters_the_program_for_a_quiet_start_and_off_takes_it_out(keys):
    startup = WindowsStartup(PROGRAM, *keys)
    assert startup.possible and not startup.on()
    startup.set(False)  # nothing there: nothing to do
    startup.set(True)
    assert startup.on() and startup._value(keys[0]) == f'"{PROGRAM}" --with-windows'
    startup.set(False)
    assert not startup.on() and startup._value(keys[0]) is None


def test_another_copy_s_entry_is_not_this_one_s(keys):
    other, startup = WindowsStartup(Path(r"D:\Try\EasyAcross.exe"), *keys), WindowsStartup(PROGRAM, *keys)
    other.set(True)
    assert not startup.on()
    startup.set(False)
    assert other.on()
    startup.set(True)
    assert startup.on() and not other.on()


@pytest.mark.parametrize("first, off", [(2, False), (3, True), (6, False), (7, True), (1, True)])
def test_turned_off_in_windows_own_list_it_says_so_and_never_changes_the_mark(keys, first, off):
    startup, mark = WindowsStartup(PROGRAM, *keys), bytes([first]) + bytes(11)
    write(keys[1], mark, winreg.REG_BINARY)
    assert not startup.turned_off_in_windows()  # not entered at all
    startup.set(True)
    assert startup.on() and startup.turned_off_in_windows() is off
    assert startup._value(keys[1]) == mark


def test_from_the_source_code_there_is_no_program_to_start(keys, monkeypatch):
    monkeypatch.delattr(windows_startup.sys, "frozen", raising=False)
    startup = WindowsStartup(windows_startup.installed_program(), *keys)
    startup.set(True)
    assert not startup.possible and not startup.on() and startup._value(keys[0]) is None


def test_the_uninstaller_takes_the_same_entry_out():
    script = (Path(__file__).resolve().parents[2] / "packaging" / "realtime_subtitles.iss").read_text(encoding="utf-8")
    assert re.search(r"RegDeleteValue\(HKEY_CURRENT_USER, '(.*)', '(.*)'\);", script).groups() == (windows_startup.RUN, ENTRY)
