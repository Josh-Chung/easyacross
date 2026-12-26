"""The user's presets on disk (issue #10, docs/presets.md F1): %APPDATA%\\RealtimeSubtitles\\presets.json.

Apart from the settings file, so neither a reset nor a damaged settings file
can touch them. What the entries mean is app/presets.py's work; here they are
only read and written. The file is replaced whole, never half-written.
"""

import json
import os
import shutil
from itertools import count
from pathlib import Path

from realtime_subtitles.infra.paths import settings_root

PRESETS_FILE = "presets.json"
VERSION = 1


def presets_path() -> Path:
    return settings_root() / PRESETS_FILE


def read_entries(path: Path) -> list | None:
    """The entries as they stand in the file; none without a file, and None when it cannot be read."""
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    entries = kept.get("presets") if isinstance(kept, dict) else None
    return entries if isinstance(entries, list) else None


def write_entries(entries: list, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps({"version": VERSION, "presets": entries}, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    os.replace(temporary, path)


def keep_aside(path: Path) -> None:
    """Copy a file the app could not wholly read to a name of its own, before a save replaces it."""
    names = (path.with_name(f"{path.stem}.unread{'' if number == 1 else f'-{number}'}{path.suffix}") for number in count(1))
    shutil.copyfile(path, next(name for name in names if not name.exists()))
