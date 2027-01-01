"""The microphone turns itself off after a time without words (docs/microphone-off-by-itself.md).

It rests: a state of this session only, kept apart from the user's own
switch in the settings, which stays on. The controller stops its stream, as
a click on Mic does, and shows it as off; switched by hand, or at Stop, the
rest is over.

Once a second it asks the subtitle model what the window shows. The time
starts when the microphone hears, its device open and its speech model
loaded, and again at each new line from it. An echo or a filler sound never
becomes a line. A sentence in progress is waited for, never cut off. A
device that comes back after its cable was out does not start it again.
"""

import time
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from realtime_subtitles.infra.log import log_event
from realtime_subtitles.recognition.engine import MICROPHONE

NEVER = 0
MINUTES = (5, 10, 30)  # [microphone] off_after_minutes; any other number counts as never
LOOK_MS = 1000


class QuietMicrophone(QObject):
    """Used from the GUI thread only."""

    rested = Signal(int)  # after how many minutes

    def __init__(self, settings: dict, model, clock: Callable[[], float] = time.monotonic):
        super().__init__()
        self._settings, self._model, self.clock = settings, model, clock  # the settings: the controller's own, live
        self.resting = False
        self._since: float | None = None  # its last new line, or when it began to hear
        self._newest = 0
        self._timer = QTimer(self, interval=LOOK_MS)
        self._timer.timeout.connect(self.look)

    def begin(self) -> None:
        """A session starts, or the microphone is switched: the time starts from zero once it hears."""
        self.resting, self._since = False, None
        self._timer.start()

    def end(self) -> None:
        self.resting = False
        self._timer.stop()

    def sources(self) -> dict:
        """Each source's switch as the user sees it: a resting microphone is off."""
        chosen = self._settings["sources"]
        return {**chosen, MICROPHONE: chosen[MICROPHONE] and not self.resting}

    def look(self) -> None:
        if not self._timer.isActive() or not self.sources()[MICROPHONE]:
            return
        newest = self._model.newest_line(MICROPHONE)
        if newest != self._newest and newest or self._since is None and self._model.hears(MICROPHONE):
            self._since = self.clock()
        self._newest = newest
        minutes = self._settings["microphone"].get("off_after_minutes")
        if minutes not in MINUTES or self._since is None or self._model.is_speaking(MICROPHONE):
            return
        if self.clock() - self._since >= minutes * 60:
            self.resting = True
            log_event("microphone_rested", MICROPHONE, minutes=minutes)
            self.rested.emit(minutes)
