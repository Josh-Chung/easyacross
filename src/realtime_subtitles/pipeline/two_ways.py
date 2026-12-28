"""PC audio's two ways of listening (docs/read-aloud.md, F5).

Ordinary loopback, always; and while a lookup is read aloud, everything but
the app's own sound (audio/own_sound_left_out.py), so a video keeps its
subtitles. The other way opens when a reading is asked for, before its first
sound, and is used from the moment it is ready until the voice can no longer
be heard. Whatever comes the ordinary way meanwhile is let go, so nothing old
waits there when it takes over again; but it is counted, so that after a
reading the stream has given exactly as much sound as the ordinary way did,
and nothing adds up over many readings. Not ready yet, or failed, the sound
comes the ordinary way and may hold the voice: the worker then puts silence
in its place (stream_worker.py).
"""

import numpy as np

from realtime_subtitles.audio.convert import RECOGNIZER_RATE
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.recognition.engine import PC_AUDIO

LATE_SECONDS = 0.02  # how far behind the clock a playing stream normally is, either way
# Closer than this to its place, a stream is left where its samples put it: the clock is coarse (about 16 ms), and
# each correction by it is a click in the file.
TOLERANCE_SECONDS = 0.05


def settled(samples: np.ndarray, owed: int) -> np.ndarray:
    """samples with as much silence in front as the stream owes, or without what it has given too much."""
    return np.concatenate([np.zeros(owed, np.float32), samples]) if owed > 0 else samples[-owed:]


def on_the_clock(samples: np.ndarray, written: int, elapsed: float) -> np.ndarray:
    """The first sound after a change of way, 16 kHz, moved to its place on the session's clock if it is far from it.
    written: the samples handed on before it."""
    behind = round((elapsed - LATE_SECONDS) * RECOGNIZER_RATE) - written - samples.size
    return samples if abs(behind) <= TOLERANCE_SECONDS * RECOGNIZER_RATE else settled(samples, behind)


class TwoWays:
    """An open ordinary stream that knows the other way; read like any other, by the capture thread."""

    def __init__(self, ordinary, own_voice: OwnVoice, open_other):
        """open_other(device): starts the other way; returns at once."""
        self.device = ordinary.device
        self.voice_left_out = False  # the last read cannot hold the app's voice
        # None, or the last read's sound came another way than the sound before it: the frames the stream owes first
        self.owed: int | None = None
        self._ahead = 0  # what the ordinary way gave during this reading, less what the other way did, in samples
        self._ordinary, self._own_voice, self._open_other = ordinary, own_voice, open_other
        self._other = None
        self._tried = False  # the other way was opened for this reading; a failed one is not opened again
        self._in_use = self._ending = False  # ending: this reading's last read that way is done

    def read_ready(self) -> np.ndarray:
        ordinary = self._ordinary.read_ready()  # always, so nothing old waits there
        if self._ending:
            self._let_go()
        near = self._own_voice.near(PC_AUDIO)
        if near and not self._tried:
            self._other, self._tried = self._open_other(self.device), True
        if self._other is not None and self._other.failed:
            log_event("own_sound_failed", PC_AUDIO, error=self._other.failed)
            self._let_go(tried=True)
        if not near:
            if self._in_use:
                self._ending = True  # once more: what was just read the ordinary way may still hold the voice
            else:
                self._let_go()
        if self._in_use:
            heard = self._other.read_ready()
            self._ahead += ordinary.size - heard.size
            return self._came(heard, voice_left_out=True)
        if self._other is not None and self._other.ready:
            self._other.read_ready()  # what it heard until now came the ordinary way
            self._in_use, self._ahead = True, 0  # from the next read on
        return self._came(ordinary, voice_left_out=False)

    def _came(self, frames: np.ndarray, voice_left_out: bool) -> np.ndarray:
        self.owed = None
        if frames.size and voice_left_out != self.voice_left_out:
            self.owed = 0 if voice_left_out else self._ahead // self.device.channels
            self.voice_left_out = voice_left_out
        return frames

    def _let_go(self, tried: bool = False) -> None:
        if self._other is not None:
            self._other.close()
        self._other, self._tried, self._in_use, self._ending = None, tried, False, False

    def close(self) -> None:
        self._let_go()
        self._ordinary.close()
