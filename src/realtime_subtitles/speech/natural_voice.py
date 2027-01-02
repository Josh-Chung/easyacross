"""The natural English voice (docs/natural-voice.md F2): Kokoro v1.0 through sherpa-onnx, on this PC (B1).

It is handed the sounds to say (english_words.py), never the text: the
library leaves a word it does not know out without a word. Making speech takes
about two thirds of the time it lasts, so a long sentence is made in parts,
each as long as the sound still waiting allows (next_part). They change at a
comma where they can; elsewhere two parts share a few words, and joining.py
hides the change inside them. What was made last is
kept in memory for hearing it again. Nothing is played or written here.
"""

import time
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from realtime_subtitles.speech.english_words import EnglishWords, read_list
from realtime_subtitles.speech.joining import join
from realtime_subtitles.speech.voices import SLOW_RATE, Sound

SPEAKER = 3  # af_heart, the one Josh chose by ear (2027-01-02)
THREADS = 2  # four gain a seventh and take the cores a session needs (measured 2027-01-02)
LOUDER = 1.33  # 2.5 dB: as loud as Windows' voice (measured 2027-01-02)
PAUSE_SECONDS = 0.35  # after a sentence: the voice leaves 0.1 s of its own
NORMAL_RATE = 0.9  # about 195 words a minute, as in lively talk; at 1.0, 210 (Josh, by ear, 2027-01-03)
SOUNDS_A_SECOND = 17  # of speech at 1.0, about
MAKING = 0.7  # seconds to make one second of speech on an idle PC; beside a session it can take 1.0 (measured 2027-01-02)
STARTING = 0.3  # seconds each part takes besides
FIRST_SECONDS = 5.0  # the most a first part gives before the shared words: with less, a long phrase runs dry
LEAST_SECONDS = 1.5  # what a later part gives at least
SHARED_SECONDS, SHARED_WORDS = 1.0, 2  # said by both parts, at least
LATER_SECONDS = 1.0  # so much later than it need be, a part may end to end with a phrase
PAUSES = ",:;—…"  # the voice pauses after these by itself
PHRASE_SECONDS = 1.0  # a part that begins with a shorter phrase, as "the day,", says it like a sentence of its own
MOST_SOUNDS = 400  # the model takes 510 at most
KEPT_SECONDS = 60  # of speech, to hear again at once; 6 MB


@dataclass
class Saying:
    """A sentence on its way: what is still to be made, and the end of the last part, kept back for the join."""

    rest: str
    slowly: bool = False
    shared: int = 0  # so many of the rest's first sounds were said by the last part too
    held: np.ndarray | None = None


def rate_of(slowly: bool) -> float:
    return SLOW_RATE if slowly else NORMAL_RATE


def next_part(sounds: str, ahead: float, making: float, slowly: bool, inside: bool) -> tuple[str, str, int]:
    """(the part to make now, the rest, how many sounds both have), with ahead seconds of sound still to be played.
    inside: it goes on in the middle of a phrase, where a silence is heard most; so a phrase is begun only with so much
    that its rest is ready in time, and on a slow PC the silence falls at a comma."""
    a_second = SOUNDS_A_SECOND * rate_of(slowly)
    most = (ahead - STARTING) / making  # longer, and the sound ends before it is ready

    def alone(sounds_there: int) -> float:
        """Of a text this long, so much first, and the rest is ready in time."""
        return LEAST_SECONDS if inside else min((STARTING + making * sounds_there / a_second) / (1 + making), FIRST_SECONDS)

    give = alone(len(sounds))
    if len(sounds) <= MOST_SOUNDS and len(sounds) / a_second <= max(most, give + 1.5 * SHARED_SECONDS):
        return sounds, "", 0
    spaces = [place for place, sound in enumerate(sounds) if sound == " "]
    every = [place for place in spaces if sounds[place - 1] in PAUSES]
    pauses = [place for place, after in zip(every, every[1:] + [len(sounds)])
              if LEAST_SECONDS * a_second <= place <= MOST_SOUNDS and after - place > PHRASE_SECONDS * a_second]
    in_time = [place for place in pauses if place <= most * a_second]
    soon = [place for place in pauses if give * a_second <= place <= (give + LATER_SECONDS) * a_second]
    early = [] if inside else [place for place in pauses if place < give * a_second]
    if in_time or soon or early:
        place = in_time[-1] if in_time else soon[0] if soon else early[-1]
        return sounds[:place], sounds[place + 1:], 0
    give = alone((pauses[0] if pauses else len(sounds)) + round(SHARED_SECONDS * a_second))  # of this phrase
    last = bisect_right(spaces, min(most * a_second, MOST_SOUNDS)) - 1  # the part ends here, and is shared from first
    first = min(last - SHARED_WORDS, bisect_right(spaces, spaces[last] - SHARED_SECONDS * a_second) - 1) if last >= 0 else -1
    if first < 0 or spaces[first] < give * a_second:  # too little that is new: longer, though the sound may end before it
        first = bisect_left(spaces, give * a_second)
        last = max(first + SHARED_WORDS, bisect_left(spaces, (spaces[first] if first < len(spaces) else 0) + SHARED_SECONDS * a_second))
    among = [place for place in every if place in spaces[first:last + 1] and place <= MOST_SOUNDS]
    if among:  # never a pause inside the shared words: how long it lasts is not known
        place = next((place for place in pauses if among[0] <= place <= among[-1] + PHRASE_SECONDS * a_second), among[0])
        return sounds[:place], sounds[place + 1:], 0
    if last < len(spaces) and spaces[last] <= MOST_SOUNDS:
        return sounds[:spaces[last]], sounds[spaces[first] + 1:], spaces[last] - spaces[first] - 1
    if len(sounds) <= MOST_SOUNDS:
        return sounds, "", 0
    place = sounds.rfind(" ", 1, MOST_SOUNDS)  # words too long to share
    place = MOST_SOUNDS if place < 0 else place
    return sounds[:place], sounds[place:].lstrip(" "), 0


class NaturalVoice:
    """For one thread at a time."""

    def __init__(self, model: Path, voices: Path, words: Path, tokens: Path):
        import sherpa_onnx  # slow to load: at the first reading, never at the app's start

        self._sherpa = sherpa_onnx
        self.making = MAKING  # as it goes now
        self._words = EnglishWords(read_list(words))
        self._made: OrderedDict[tuple, tuple] = OrderedDict()  # by what was still to be said: the part that was made then
        kokoro = sherpa_onnx.OfflineTtsKokoroModelConfig(model=str(model), voices=str(voices), tokens=str(tokens), lexicon=str(words))
        self._tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(kokoro=kokoro, num_threads=THREADS)))

    def sounds(self, sentence: str, spell_unknown: bool) -> str | None:
        """What to say for it; None when it has a word this voice cannot say."""
        said, unknown = self._words.sounds(sentence, spell_unknown)
        return None if unknown else said

    def speak(self, saying: Saying, ahead: float) -> tuple[Sound, float]:
        """(saying's next piece of sound, the seconds it took to make: 0 from memory), with ahead seconds of sound still to be played."""
        part, rest, shared, samples, rate, took = self._part(saying, ahead)
        if saying.held is not None:
            samples = join(saying.held, samples, rate, saying.shared / len(part) * len(samples) / rate)
        saying.held = None
        if shared:
            back = len(samples) - round((shared / len(part) * len(samples) / rate * 1.25 + 0.15) * rate)
            samples, saying.held = samples[:back], samples[back:]
        saying.rest, saying.shared = rest, shared
        pause = round(rate * PAUSE_SECONDS / rate_of(saying.slowly)) if not rest and part[-1] in ".!?" else 0
        pcm = (np.clip(samples * LOUDER, -1.0, 1.0) * 32767).astype("<i2").tobytes() + b"\0\0" * pause
        return Sound(pcm, rate, 1, 16), took

    def _part(self, saying: Saying, ahead: float) -> tuple:
        """(part, rest, shared, samples, rate, seconds it took): made now, or as it was when it was last heard."""
        asked = saying.rest, saying.slowly, saying.shared
        if asked in self._made:
            self._made.move_to_end(asked)
            return *self._made[asked], 0.0
        began = time.perf_counter()
        part, rest, shared = next_part(saying.rest, ahead, self.making, saying.slowly, saying.held is not None)
        how = self._sherpa.GenerationConfig()
        how.sid, how.speed = SPEAKER, rate_of(saying.slowly)
        how.phoneme_codepoints = [[ord(sound) for sound in part]]
        made = self._tts.generate("", how)
        samples, rate = np.asarray(made.samples, dtype=np.float32), made.sample_rate
        if not samples.size:
            raise OSError("the natural voice gave no sound")
        took = time.perf_counter() - began
        self.making = max(MAKING, (self.making + took * rate / samples.size) / 2)
        self._made[asked] = part, rest, shared, samples, rate
        while sum(len(one[3]) / one[4] for one in self._made.values()) > KEPT_SECONDS and len(self._made) > 1:
            self._made.popitem(last=False)
        return part, rest, shared, samples, rate, took
