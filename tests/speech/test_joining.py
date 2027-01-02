"""Two recordings of the same words made into one (docs/natural-voice.md F3)."""

import numpy as np

from realtime_subtitles.speech.joining import join

RATE = 24000
TONES = [300, 900, 450, 1400, 600, 2000, 350, 1100, 750, 1700]  # each one is a "word"


def words(which, each=0.2, loud=0.3):
    at = np.arange(round(RATE * each)) / RATE
    fade = np.minimum(1, np.minimum(at, at[::-1]) / 0.02)
    return np.concatenate([loud * fade * np.sin(2 * np.pi * TONES[one] * at) for one in which]).astype(np.float32)


def heard(sound, each=0.2):
    """The word in the middle of each 0.2 s."""
    size, out = round(RATE * each), []
    for start in range(0, len(sound) - size // 2, size):
        piece = sound[start + size // 4:start + 3 * size // 4]
        loudest = np.fft.rfftfreq(len(piece), 1 / RATE)[np.abs(np.fft.rfft(piece)).argmax()]
        out.append(int(np.argmin([abs(tone - loudest) for tone in TONES])))
    return out


def test_every_word_is_there_once_and_in_order():
    joined = join(words([1, 2, 3, 4, 5, 6]), words([2, 3, 4, 5, 6, 7, 8, 9]), RATE, 1.0)
    assert heard(joined) == [1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_the_change_is_no_jump():
    joined = join(words([1, 2, 3, 4, 5, 6]), words([2, 3, 4, 5, 6, 7, 8, 9], loud=0.25), RATE, 1.0)
    assert np.abs(np.diff(joined)).max() <= 2 * np.pi * max(TONES) / RATE * 0.3 * 1.05


def test_two_that_are_not_alike_or_are_silent_still_give_sound():
    assert len(join(words([1, 1, 1, 1, 1]), words([8, 9, 8, 9, 8, 9]), RATE, 1.0)) > RATE
    silence = np.zeros(RATE, np.float32)
    assert np.isfinite(join(silence, np.concatenate([silence, silence]), RATE, 0.8)).all()
