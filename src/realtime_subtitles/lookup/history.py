"""The lookup history (#7, F5): the last HISTORY_SIZE lookups of this run, newest first.

In memory only (B1): nothing here touches the disk, and the lookups are gone
when the app quits; only the lookups file and the cards, while saving is on,
keep them (F6; docs/lookup-study.md). Each holds what the popup showed: the selected text whole, and
its translation with any hidden private part put back. Kept on the GUI
thread, where the popup shows each translation, so it needs no lock.
"""

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

HISTORY_SIZE = 1000  # 100 until 2026-12-30; the window shows 100 at a time (docs/lookup-study.md F1, F2)


@dataclass(frozen=True)
class Lookup:
    """One lookup as the popup showed it."""

    time: datetime  # as its translation came
    text: str
    translation: str
    language: str = ""  # the one text is in, "": not known; both only to read them aloud
    into: str = ""  # the one translation is in
    hidden: tuple[str, ...] = ()  # the private parts the user hid from the translator: the disk never gets them


class LookupHistory:
    """The last HISTORY_SIZE lookups of this run, newest first; changed() is called after each change."""

    def __init__(self, changed: Callable[[], None] = lambda: None, now: Callable[[], datetime] = datetime.now):
        self._lookups: deque[Lookup] = deque(maxlen=HISTORY_SIZE)
        self._changed, self._now = changed, now
        self._cleared: list[Lookup] = []  # what the last Clear took, while it can be undone

    def add(self, text: str, translation: str, language: str = "", into: str = "",
            hidden: tuple[str, ...] = ()) -> None:
        """Keep a lookup as the newest; past HISTORY_SIZE, the oldest is forgotten."""
        self._lookups.appendleft(Lookup(self._now(), text, translation, language, into, hidden))
        self._changed()

    def lookups(self) -> list[Lookup]:
        """Newest first; a copy, which a later lookup does not change."""
        return list(self._lookups)

    def clear(self) -> None:
        """Take every lookup away: the history window's Clear. They are forgotten once it can't be undone."""
        self._cleared = self.lookups()
        self._lookups.clear()
        self._changed()

    def undo_clear(self) -> None:
        """Put back what the last Clear took, behind the lookups made since."""
        self._lookups = deque((self.lookups() + self._cleared)[:HISTORY_SIZE], maxlen=HISTORY_SIZE)
        self._cleared = []
        self._changed()

    def forget_cleared(self) -> None:
        """The window with Undo has closed."""
        self._cleared = []
