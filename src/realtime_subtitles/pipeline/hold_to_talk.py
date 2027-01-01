"""Hold to talk: a microphone that is off, but ready, is heard while a key is down (docs/hold-to-talk.md).

The app says whether the microphone is on, and which key it is. The
microphone's capture thread asks state() around each read, so no work in the
window can hold a press up. What it read while the answer is WAITING it
replaces with silence, before the recognizer and the audio file. The key is
looked at only then: never while the microphone is on, and with no stream
nothing asks. No press is logged.
"""

import time
from typing import Callable

from realtime_subtitles.infra.key_state import DEFAULT_KEY, KEYS
from realtime_subtitles.infra.wording import t

OPEN = "open"  # the microphone is on: all of it is heard, whatever the key does
WAITING = "waiting"  # off, and the key is up
HEARD = "heard"  # off, and the key is down, or was a moment ago
TAIL_SECONDS = 0.3  # heard this long after the key is let go, so the last word is whole


def key_label(name: str) -> str:
    return {"right_ctrl": t("Right Ctrl"), "right_alt": t("Right Alt"), "right_shift": t("Right Shift")}.get(name, name.upper())


class HoldToTalk:
    """Told by the session's thread, asked by the microphone's capture thread."""

    def __init__(self, is_down: Callable[[int], bool], clock: Callable[[], float] = time.monotonic):
        self._is_down, self._clock = is_down, clock
        self._now = (True, DEFAULT_KEY)  # whether the microphone is on, and the key: replaced whole
        self._down_at = float("-inf")

    def set(self, on: bool, key: str) -> None:
        """A key the app does not know, written into the settings file by hand, counts as the default one."""
        self._now = (on, key if isinstance(key, str) and key in KEYS else DEFAULT_KEY)

    def state(self) -> str:
        on, key = self._now
        if on:
            return OPEN
        if self._is_down(KEYS[key]):
            self._down_at = self._clock()
            return HEARD
        return HEARD if self._clock() - self._down_at < TAIL_SECONDS else WAITING

    def words(self, state: str) -> str:
        """What the window says in this state."""
        return {OPEN: "", HEARD: t("Hearing you"), WAITING: t("Mic off: hold {key} to talk", key=key_label(self._now[1]))}[state]
