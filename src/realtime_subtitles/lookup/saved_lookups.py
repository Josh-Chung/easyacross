"""The lookups of earlier days, read back from the daily files (docs/lookup-study.md F1).

The files are the user's: they are only read (output/lookups_file.py writes
them). Opening a year of them for the first time takes seconds, so read() is
for a thread of its own and hands on the newest ones first; after that a file
is read again only when its size or time changed. What does not have an
entry's form, after a user's own edit, is passed over.
"""

import re
from datetime import date, datetime, time
from pathlib import Path
from typing import Callable, Iterable

from realtime_subtitles.lookup.history import Lookup
from realtime_subtitles.speech.writing import written_language

FIRST = 100  # handed on as soon as they are read: what the window shows at first
_NAME = re.compile(r"lookups_(\d{4}-\d\d-\d\d)\.txt")
_ENTRY = re.compile(r"^(\d\d:\d\d:\d\d)\n(.+)\n(.+)(?:\n\n|\n?\Z)", re.MULTILINE)


def entries_of(text: str, day: date) -> list[Lookup]:
    """A daily file's lookups, in its order; the languages, which it does not say, are told by the letters."""
    found = []
    for clock, words, translation in _ENTRY.findall(text):
        try:
            at = datetime.combine(day, time.fromisoformat(clock))
        except ValueError:  # 25:61:00
            continue
        found.append(Lookup(at, words, translation, written_language(words), written_language(translation)))
    return found


def _days(folders: Iterable[Path]) -> list[tuple[date, Path]]:
    """Every daily file, newest first."""
    found = []
    for folder in dict.fromkeys(folders):
        try:
            names = [(path, _NAME.fullmatch(path.name)) for path in folder.iterdir()]
        except OSError:  # missing, or a drive that is not plugged in
            continue
        for path, name in names:
            try:
                found += [(date.fromisoformat(name[1]), path)] if name else []
            except ValueError:  # lookups_2026-13-45.txt
                continue
    return sorted(found, key=lambda one: one[0], reverse=True)


class SavedLookups:
    """before: when this run began. Its own lookups are in memory, so the files give only the older ones."""

    def __init__(self, before: datetime):
        self._before = before.replace(microsecond=0)  # the files' times are whole seconds
        self._read: dict[Path, tuple[tuple[int, int], list[Lookup]]] = {}  # by file: its size and time, its lookups

    def read(self, folders: Iterable[Path], arrived: Callable[[list[Lookup]], None] = lambda lookups: None) -> list[Lookup]:
        """Every saved lookup, newest first; arrived() gets the first ones early when there are many."""
        days, lookups, told = _days(folders), [], False
        for place, (day, path) in enumerate(days):
            lookups += [lookup for lookup in self._file(path, day) if lookup.time < self._before]
            if not told and len(lookups) >= FIRST and place + 1 < len(days) and days[place + 1][0] != day:
                told = True
                arrived(_newest_first(lookups))
        known = {path for _, path in days}
        self._read = {path: kept for path, kept in self._read.items() if path in known}
        return _newest_first(lookups)

    @property
    def files(self) -> int:
        """How many files the last read() went through."""
        return len(self._read)

    def _file(self, path: Path, day: date) -> list[Lookup]:
        try:
            now = path.stat()
            stamp = (now.st_size, now.st_mtime_ns)
            if path not in self._read or self._read[path][0] != stamp:
                text = path.read_text(encoding="utf-8-sig", errors="replace")
                self._read[path] = stamp, entries_of(text, day)
        except OSError:  # gone or held by another program: without it, and asked again next time
            self._read.pop(path, None)
            return []
        return self._read[path][1]


def matching(lookups: list[Lookup], words: str) -> list[Lookup]:
    """Those whose text or translation holds words; capitals, spaces and line breaks make no difference."""
    wanted = _plain(words)
    return [one for one in lookups if wanted in _plain(one.text) or wanted in _plain(one.translation)] if wanted else lookups


def _plain(text: str) -> str:
    return " ".join(text.casefold().split())


def _newest_first(lookups: list[Lookup]) -> list[Lookup]:
    return sorted(reversed(lookups), key=lambda lookup: lookup.time, reverse=True)
