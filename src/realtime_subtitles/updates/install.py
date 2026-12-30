"""Handing over to the installer, and the copy made before going back (docs/app-updates.md F5, F8).

The app closes first. The installer then waits for it, puts the old program
back if anything fails, and opens the app again (packaging/realtime_subtitles.iss).
"""

import ctypes
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.infra.presets_file import presets_path
from realtime_subtitles.infra.settings import user_settings_path
from realtime_subtitles.lookup.cards import BEFORE_GOING_BACK
from realtime_subtitles.lookup.cards import FILE as CARDS
from realtime_subtitles.updates.releases import installer_name


def own_version() -> str:
    """The installed app's version; "" when it runs from source or from a folder no installer made."""
    program = Path(sys.executable)
    if not getattr(sys, "frozen", False) or not (program.parent / "unins000.exe").is_file():
        return ""
    return tomllib.loads((Path(sys._MEIPASS) / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def folder() -> Path:
    return data_root() / "updates"


def clear() -> None:
    """What was downloaded is no longer needed; a file still held stays until the next time."""
    shutil.rmtree(folder(), ignore_errors=True)


def command(installer: Path, program: Path) -> list[str]:
    return [str(installer), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS", f"/REOPEN={program}",
            f"/LOG={installer.with_suffix('.log')}"]


def start(version: str) -> None:
    """Start the installer of this version, once the app has finished; raises OSError when Windows does not let it."""
    ctypes.windll.kernel32.SetDllDirectoryW(None)  # PyInstaller's own folder would pass on to the installer
    subprocess.Popen(command(folder() / installer_name(version), Path(sys.executable)), close_fds=True,
                     env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


def copy_before_going_back() -> Path:
    """The settings, the presets and the cards, copied beside them over an earlier copy; raises OSError."""
    beside = user_settings_path().parent
    place = beside / BEFORE_GOING_BACK
    shutil.rmtree(place, ignore_errors=True)
    place.mkdir(parents=True, exist_ok=True)
    for file in (user_settings_path(), presets_path(), beside / CARDS):
        if file.is_file():
            shutil.copy2(file, place / file.name)
    return place
