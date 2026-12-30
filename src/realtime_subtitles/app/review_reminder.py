"""The daily notice that cards are due, and their number in the tray menu (docs/review-reminder.md F2, F3).

Looks a little after the start, then once a minute -- which also covers a new
day, and a PC that was asleep at the chosen hour -- and at once when a session
stops or the cards change. The notice holds how many cards are due, never
their text. Lives on the GUI thread.
"""

from datetime import datetime
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from realtime_subtitles.app.lookup_study import LookupStudy
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.infra.told import Told
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.reminder import time_to_remind

FIRST_LOOK_MS = 10_000  # after the start: the tray icon is there by then, and the start is over
LOOK_MS = 60_000


class ReviewReminder(QObject):
    review_asked = Signal()  # a click on the notice
    due_changed = Signal(int)

    def __init__(self, settings: dict, study: LookupStudy, told: Told, running: Callable[[], bool],
                 say: Callable[[str], None], now: Callable[[], datetime] = datetime.now):
        super().__init__()
        self._settings, self._study, self._told = settings, study, told
        self._running, self._say, self._now = running, say, now
        self._last_said = self._notice = None  # the notice the tray showed last, and this one's words
        self._started = False
        study.cards_changed.connect(self.count)
        study.answered.connect(lambda: told.set_card_day(self._now().date()))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.look)

    def start(self) -> None:
        QTimer.singleShot(FIRST_LOOK_MS, self, self._begin)

    def _begin(self) -> None:
        self._started = True
        self._timer.start(LOOK_MS)
        self.look()

    def stop(self) -> None:
        self._started = False
        self._timer.stop()

    def count(self) -> int:
        count = len(self._study.due())
        self.due_changed.emit(count)
        return count

    def look(self) -> None:
        """Remind now, if it is time."""
        count, now, lookups = self.count(), self._now(), self._settings["lookups"]
        if not time_to_remind(now, lookups["remind"], lookups["remind_hour"], self._running(), self._study.due(),
                              self._told.card_day()):
            return
        self._told.set_card_day(now.date())
        self._notice = (t("1 card is due today. Click to review.") if count == 1 else
                        t("{count} cards are due today. Click to review.", count=count))
        log_event("review_reminded", cards=count)
        self._say(self._notice)

    def session_changed(self, running: bool) -> None:
        if self._started and not running:
            self.look()

    def said(self, text: str) -> None:
        """Any notice the tray shows: a click belongs to the last one."""
        self._last_said = text

    def clicked(self) -> None:
        if self._notice is not None and self._last_said == self._notice:
            self.review_asked.emit()
