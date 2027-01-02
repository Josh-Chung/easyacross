"""The natural English voice (docs/natural-voice.md F2): Kokoro v1.0 through sherpa-onnx, on this PC (B1).

It is handed the sounds to say (english_words.py), never the text: the
library leaves a word it does not know out without a word. Making speech takes
about two thirds of the time it lasts, so a text is made in parts: a short one
first, so it starts soon, then each as long as the sound still waiting allows
(part_of). Nothing is played or written here.
"""

import re
import time
from pathlib import Path

import numpy as np

from realtime_subtitles.speech.english_words import EnglishWords, read_list
from realtime_subtitles.speech.voices import SLOW_RATE, Sound

SPEAKER = 3  # af_heart, the one Josh chose by ear (2027-01-02)
THREADS = 2  # four gain a seventh and take the cores a session needs (measured 2027-01-02)
LOUDER = 1.33  # 2.5 dB: as loud as Windows' voice (measured 2027-01-02)
PAUSE_SECONDS = 0.35  # after a sentence: the voice leaves 0.1 s of its own
SOUNDS_A_SECOND = 17  # of speech, about
FIRST_SECONDS = 2.2  # the longest first part: it takes about 1.5 s to make
MAKING = 0.7  # seconds to make one second of speech on an idle PC; beside a session it can take 1.0 (measured 2027-01-02)
LEAST_SECONDS = 1.0  # a shorter part sounds cut off
MOST_SOUNDS = 400  # the model takes 510 at most
_MARK = re.compile(r"(?<=[,;:—.!?]) ")
_BEFORE = ("and but or because that which who when while if with for in on at from by than as into about after before "
           "whether until since without through where how so to of is are was were has have had will would can could should must").split()


def seconds_of(sounds: str) -> float:
    """About how long it takes to say them, at the normal speed."""
    return len(sounds) / SOUNDS_A_SECOND


def breaks_before(said: set[str]) -> re.Pattern:
    """The places before one of these words, where a speaker may take a breath."""
    return re.compile(rf" (?=(?:{'|'.join(map(re.escape, sorted(filter(None, said), key=len, reverse=True)))}) )")


class NaturalVoice:
    """For one thread at a time."""

    def __init__(self, model: Path, voices: Path, words: Path, tokens: Path):
        import sherpa_onnx  # slow to load: at the first reading, never at the app's start

        self._sherpa = sherpa_onnx
        self.making = MAKING  # as it goes now
        self._words = EnglishWords(read_list(words))
        self._soft = breaks_before({self._words.sounds(word)[0] for word in _BEFORE} | {"tə", "tʊ"})
        kokoro = sherpa_onnx.OfflineTtsKokoroModelConfig(model=str(model), voices=str(voices), tokens=str(tokens), lexicon=str(words))
        self._tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(kokoro=kokoro, num_threads=THREADS)))

    def sounds(self, sentence: str, spell_unknown: bool) -> str | None:
        """What to say for it; None when it has a word this voice cannot say."""
        said, unknown = self._words.sounds(sentence, spell_unknown)
        return None if unknown else said

    def part_of(self, sounds: str, ahead: float) -> tuple[str, str]:
        """(the part to make now, the rest), with ahead seconds of sound still to be played."""
        most = max(FIRST_SECONDS, ahead / self.making)
        if seconds_of(sounds) <= most + LEAST_SECONDS / 2 and len(sounds) <= MOST_SOUNDS:
            return sounds, ""
        marks, words = ([found.start() for found in breaks.finditer(sounds)
                         if seconds_of(sounds[:found.start()]) >= LEAST_SECONDS
                         and seconds_of(sounds[found.end():]) >= LEAST_SECONDS] for breaks in (_MARK, self._soft))
        place = next((max(fitting) for places in (marks, words)
                      if (fitting := [place for place in places if seconds_of(sounds[:place]) <= most])), None)
        place = place or min(marks + words, default=len(sounds))  # too long for most, yet sooner than the whole
        if place > MOST_SOUNDS:
            place = sounds.rfind(" ", 1, MOST_SOUNDS)
            place = MOST_SOUNDS if place < 0 else place
        return sounds[:place], sounds[place:].lstrip(" ")

    def speak(self, sounds: str, slowly: bool) -> tuple[Sound, float]:
        """(the sound, the seconds it took to make)."""
        began = time.perf_counter()
        how = self._sherpa.GenerationConfig()
        how.sid, how.speed = SPEAKER, SLOW_RATE if slowly else 1.0
        how.phoneme_codepoints = [[ord(sound) for sound in sounds]]
        made = self._tts.generate("", how)
        samples = np.asarray(made.samples, dtype=np.float32)
        if not samples.size:
            raise OSError("the natural voice gave no sound")
        pause = round(made.sample_rate * PAUSE_SECONDS / how.speed) if sounds[-1] in ".!?" else 0
        pcm = (np.clip(samples * LOUDER, -1.0, 1.0) * 32767).astype("<i2").tobytes() + b"\0\0" * pause
        took = time.perf_counter() - began
        self.making = max(MAKING, (self.making + took * made.sample_rate / samples.size) / 2)
        return Sound(pcm, made.sample_rate, 1, 16), took
