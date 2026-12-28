"""The app's own voice, reading a lookup aloud: what every listening source must not hear (docs/read-aloud.md, F5).

One OwnVoice serves the whole app. The player says when the voice speaks and
when it has ended; each source asks may_be_heard() after every read of its
device, and hands on silence in place of what it read while the answer is
yes. Asked after the read, not before, it is right however long the read
took: sound that holds the voice was read after speaks(), and speaks() is
called before the first sound is played. So nothing waits for anything, and
a device opened again, a source switched on or a session started while the
voice speaks is covered like any other.
"""

import time

from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO

# How long after its end the voice may still come in: the sound on its way through Windows, and for the
# microphone the loudspeakers' own delay and the room's echo.
ECHO_SECONDS = {PC_AUDIO: 0.1, MICROPHONE: 0.3}


class OwnVoice:
    """Told by the player's thread, asked by the capture threads."""

    def __init__(self):
        self._speaking = False
        self._ended_at = float("-inf")

    def speaks(self) -> None:
        """Before the first sound of a reading is played."""
        self._speaking = True

    def ended(self) -> None:
        """After the last one, however the reading ended."""
        self._ended_at = time.monotonic()  # first, so no moment lies between the two
        self._speaking = False

    def may_be_heard(self, source: str) -> bool:
        return self._speaking or time.monotonic() - self._ended_at < ECHO_SECONDS[source]
