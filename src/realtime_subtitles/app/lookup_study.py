"""The lookups to look back on and to learn, as the windows see them (docs/lookup-study.md).

Lives on the GUI thread, between the windows and the three places a lookup
is kept: this run's history, the daily files and the cards. Earlier days and
cards show only while Save lookups is on (B1); turned off, they are not
shown and nothing is deleted. The daily files are read on a thread of their
own, since the first reading of a year of them takes seconds.
"""

import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Signal

from realtime_subtitles.infra.log import log_event
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.cards import Card, Cards
from realtime_subtitles.lookup.history import Lookup, LookupHistory
from realtime_subtitles.lookup.saved_lookups import SavedLookups
from realtime_subtitles.output.save_folder import resolve

REVIEW_AT_ONCE = 20  # cards in one review (Josh, 2026-12-29)


def _on_a_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="saved-lookups", daemon=True).start()


class LookupStudy(QObject):
    """One for the whole app."""

    lookups_changed = Signal()
    cards_changed = Signal()
    saving_changed = Signal(bool)
    answered = Signal()  # a review's answer is kept
    turn_on_asked = Signal()  # the user's click on Turn on and star
    failed = Signal(str)  # words for the user
    _read = Signal(int, object, bool)  # from the reading thread: (which reading, lookups, whether they are all)

    def __init__(self, settings: dict, history: LookupHistory, default_folder: Path, cards_folder: Path,
                 run: Callable[[Callable[[], None]], None] = _on_a_thread, cards: Cards | None = None):
        super().__init__()
        self._settings, self._history, self._default_folder, self._run = settings, history, default_folder, run
        self._cards = cards or Cards(cards_folder, damaged=self._tell_damaged)
        self._files, self._one_at_a_time = SavedLookups(before=datetime.now()), threading.Lock()
        self._saved: list[Lookup] = []
        self._reading, self.loading = 0, False
        self._read.connect(self._arrived)

    @property
    def saving(self) -> bool:
        return self._settings["lookups"]["save"]

    def lookups(self) -> list[Lookup]:
        """Newest first: this run's, then, while Save lookups is on, the earlier ones read so far."""
        return self._history.lookups() + (self._saved if self.saving else [])

    def load(self) -> None:
        """Read the daily files, on another thread; lookups_changed tells when there is something new."""
        if not self.saving:
            return
        self._reading, self.loading = self._reading + 1, True
        number, folders = self._reading, [resolve(self._settings["save_folder"]["path"]), self._default_folder]

        def read() -> None:
            with self._one_at_a_time:
                began = time.perf_counter()
                lookups = self._files.read(folders, lambda first: self._read.emit(number, first, False))
                log_event("lookups_loaded", files=self._files.files, lookups=len(lookups),
                          ms=round((time.perf_counter() - began) * 1000))
            self._read.emit(number, lookups, True)

        self._run(read)

    def _arrived(self, number: int, lookups: list[Lookup], whole: bool) -> None:
        if number != self._reading:  # another folder was chosen meanwhile, or saving turned off
            return
        if not whole and self._saved:  # the first ones only: more is shown already
            return
        news = lookups != self._saved or whole and not lookups
        self._saved, self.loading = lookups, not whole
        if news:
            self.lookups_changed.emit()

    def setting_changed(self, section: str, key: str, value) -> None:
        """Save lookups or the save folder, as it is now."""
        if (section, key) not in (("lookups", "save"), ("save_folder", "path")):
            return
        self._saved, self.loading = [], False
        self._reading += 1
        self.load()
        if section == "lookups":
            self.saving_changed.emit(value)
            self.cards_changed.emit()
        self.lookups_changed.emit()

    # The cards

    def starred(self, lookup: Lookup) -> bool:
        return self.saving and self._asked(lambda: self._cards.starred(lookup.text, lookup.hidden), False)

    def toggle(self, lookup: Lookup) -> None:
        """A click on a lookup's star, while Save lookups is on."""
        if self.starred(lookup):
            self._keep(lambda: self._cards.unstar(lookup.text, lookup.hidden))
        else:
            self._star(lookup)

    def turn_on_and_star(self, lookup: Lookup) -> None:
        """The user's yes to saving: it is turned on, and the lookup starred."""
        self.turn_on_asked.emit()
        if self.saving:
            self._star(lookup)

    def _star(self, lookup: Lookup) -> None:
        self._keep(lambda: self._cards.star(lookup.text, lookup.translation, lookup.language, lookup.into, lookup.hidden))

    def cards(self) -> list[Card]:
        """Every card, the newest star first."""
        return self._asked(self._cards.all, []) if self.saving else []

    def due(self) -> list[Card]:
        """The cards to review today, the longest overdue first."""
        return self._asked(self._cards.due, []) if self.saving else []

    def answer(self, card: Card, known: bool) -> bool:
        """Got it (known) or Again; whether the answer is kept."""
        kept = self._keep(lambda: self._cards.answer(card, known))
        if kept:
            self.answered.emit()
        return kept

    def forget_all(self) -> None:
        self._keep(self._cards.forget_all)

    def _asked(self, ask: Callable, otherwise):
        try:
            return ask()
        except OSError:  # held by another program: asked again at the next look
            return otherwise

    def _keep(self, change: Callable[[], None]) -> bool:
        try:
            change()
        except OSError as error:
            log_event("cards_not_saved", error=type(error).__name__)
            self.failed.emit(t("The starred lookups could not be saved. Try again in a moment."))
            return False
        self.cards_changed.emit()
        return True

    def _tell_damaged(self) -> None:
        self.failed.emit(t("The file of starred lookups was damaged. It is kept aside, and the copy from before its last "
                           "change is used."))
