"""What updating has to remember, in updates.json beside the settings (docs/app-updates.md F2, F5), and what is
offered because of it. Days and version numbers only; GitHub's last answer is kept beside it, so that a restart on the
same day still knows the versions. A lost or damaged file means one more notice, nothing worse.
"""

import json
import os
import re
from datetime import date
from pathlib import Path

from realtime_subtitles.updates.releases import Release, numbers, read_list

FILE, LIST_FILE = "updates.json", "updates_list.json"
_VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}")


class Kept:
    def __init__(self, folder: Path):
        self._path, self._kept = folder / FILE, {}
        try:
            kept = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self._kept = kept if isinstance(kept, dict) else {}

    def version(self, name: str) -> str:
        """told: the newest version a notice named; skipped; left: gone back from; installing, and replaced: the
        version that was in use then. "" when there is none."""
        value = self._kept.get(name)
        return value if isinstance(value, str) and _VERSION.fullmatch(value) else ""

    def checked(self) -> date | None:
        try:
            return date.fromisoformat(self._kept.get("checked"))
        except (TypeError, ValueError):
            return None

    def keep(self, **values: str) -> None:
        """Each value under its name; "" forgets it."""
        self._kept.update(values)
        self._kept = {name: value for name, value in self._kept.items() if value != ""}
        self._write(self._path, (json.dumps(self._kept, indent=2) + "\n").encode("utf-8"))

    def releases(self) -> list[Release]:
        """The versions in GitHub's last answer."""
        try:
            return read_list(self._path.with_name(LIST_FILE).read_bytes())
        except (OSError, ValueError):
            return []

    def keep_releases(self, answer: bytes) -> None:
        self._write(self._path.with_name(LIST_FILE), answer)

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        new = path.with_name(path.name + ".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            new.write_bytes(data)
            os.replace(new, path)
        except OSError:  # held or full: it holds for this run
            pass


def time_to_check(on: bool, last: date | None, today: date) -> bool:
    """Once a day at most; a clock set back counts as another day."""
    return on and last != today


def offered(releases: list[Release], own: str, kept: Kept) -> Release | None:
    """The newest version, when it is newer than the one in use, not skipped, and newer than one gone back from."""
    if not releases or not releases[0].newer_than(own) or releases[0].version == kept.version("skipped"):
        return None
    left = kept.version("left")
    return None if left and numbers(releases[0].version) <= numbers(left) else releases[0]
