"""Starting the app when its user signs in to Windows (docs/review-reminder.md F5).

The choice is one entry in this user's Run key, which holds the command
Windows runs at sign-in (at most 260 characters; learn.microsoft.com,
"Run and RunOnce Registry Keys", read 2026-12-30). It is kept nowhere else, so
the settings cannot disagree with it.

The user can also turn the app off in Windows' own list of startup apps.
Windows then leaves the entry and marks it under StartupApproved. Microsoft
does not document that mark: its first byte is odd for an app turned off, as
others describe it. It is only read here, never written: the app does not
overrule what its user told Windows.
"""

import os
import sys
import winreg
from pathlib import Path

ENTRY = "EasyAcross"
FLAG = "--with-windows"  # app/one_copy.py and app/main.py know it
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
WINDOWS_LIST = "ms-settings:startupapps"  # learn.microsoft.com, "Launch Windows Settings", read 2026-12-30


def installed_program() -> Path | None:
    """The packaged app's own program; None when it runs from its source code."""
    return Path(sys.executable).with_name("EasyAcross.exe") if getattr(sys, "frozen", False) else None


class WindowsStartup:
    def __init__(self, program: Path | None, run: str = RUN, approved: str = APPROVED):
        self._command = f'"{program}" {FLAG}' if program else None
        self._run, self._approved = run, approved

    @property
    def possible(self) -> bool:
        return self._command is not None

    def on(self) -> bool:
        """Whether this program is the one entered."""
        kept = self._value(self._run)
        return self.possible and isinstance(kept, str) and kept.lower() == self._command.lower()

    def turned_off_in_windows(self) -> bool:
        mark = self._value(self._approved)
        return self.on() and isinstance(mark, bytes) and len(mark) > 0 and mark[0] % 2 == 1

    def set(self, on: bool) -> None:
        """Raises OSError when Windows refuses. Another copy's entry is replaced by turning this one on, and is left
        alone by turning this one off."""
        if on and self.possible:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self._run) as key:
                winreg.SetValueEx(key, ENTRY, 0, winreg.REG_SZ, self._command)
        elif self.on():
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._run, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, ENTRY)

    def open_windows_list(self) -> None:
        os.startfile(WINDOWS_LIST)

    @staticmethod
    def _value(path: str):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                return winreg.QueryValueEx(key, ENTRY)[0]
        except OSError:  # no such key or entry
            return None
