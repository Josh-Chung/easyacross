"""The session's audio file's own copy of one source, in full quality (docs/audio-quality.md).

Made in the capture thread from the same frames as the recognizer's copy, after
what must be left out has become silence. Counted in the file's own samples; the
recognizer's copy leads, so every stretch of silence ends both at one place on
the session's clock, and they cannot drift apart. A stretch nothing is given
for is silence in the file (AF3).
"""

import numpy as np

from realtime_subtitles.audio.convert import RECOGNIZER_RATE, Resampler, to_sides


def full_copy(tap, source: str) -> "FullCopy | None":
    """The copy this audio file wants besides the recognizer's; None when it takes the recognizer's own."""
    return FullCopy(tap, source) if getattr(tap, "rate", RECOGNIZER_RATE) != RECOGNIZER_RATE else None


class FullCopy:
    def __init__(self, tap, source: str):
        self._tap, self._source = tap, source
        self._ratio = tap.rate // RECOGNIZER_RATE  # the file's samples for each of the recognizer's
        self._place = 0  # the next sample's, in the file's samples
        self._resamplers: list[Resampler] = []

    def opened(self, rate: int) -> None:
        """A device was opened, at this rate."""
        self._resamplers = [Resampler(rate, self._tap.rate) for _side in range(2)]

    def silence_until(self, position: int) -> None:
        """Nothing is heard up to this place, counted in the recognizer's samples."""
        self._place = max(self._place, position * self._ratio)

    def sound(self, frames: np.ndarray, channels: int, choice: str, moved: int) -> None:
        """What was just read. moved: how many samples the recognizer's copy gained in front of it (fewer than 0: lost),
        to come to its place on the clock."""
        sides = to_sides(frames, channels, choice)
        heard = [resampler.process(side) for resampler, side in zip(self._resamplers, sides)]
        sound = heard[0] if len(heard) == 1 else np.stack(heard, axis=1)
        if moved < 0:
            sound = sound[-moved * self._ratio:]
        else:
            self._place += moved * self._ratio
        self._tap.add(self._source, self._place, sound)
        self._place += len(sound)
