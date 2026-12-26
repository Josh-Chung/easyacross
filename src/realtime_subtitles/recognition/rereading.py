"""Re-reading: a whole-sentence model shows words while people speak (issue #2, docs/more-languages-prd.md F5).

A whole-sentence model (SenseVoice, Parakeet) hears more accurately than a
streaming one, but only reads sound that is already there. So the phrase
still being spoken is read again and again: every read_every seconds of new
sound, or 1.3 times what the last reading took if that is longer, so
readings never pile up on a slow PC. Each reading is a partial, and a word
already shown may still change in the next one.

A line closes as a final in four ways:
- **A sentence end two readings agree on,** once the words after it are
  TAIL seconds old: the next words may still join the sentence until then.
  Its sound is let go, and the phrase goes on from there.
- **Words that stopped** while the sound goes on, as noise or music does:
  two readings agree, and the last word is STILL seconds old.
- **A long phrase** with none of these, past LONG seconds, is cut before a
  word, at the longest gap that is still RECENT, so the line shows soon
  after its last word. With no such gap for WAIT seconds more, any gap will
  do; past HARD, it closes whole.
- **The end of the phrase:** voice is heard no more, and the sound has been
  quiet for PAUSE seconds. Then the whole phrase is read once more, unless
  the last reading already heard all but that quiet.

A song must not depend on the voice detector: fed sound whose loudness boost
changed with every piece, it heard voice in 17% of a French song (83% at a
fixed boost), and most of the song was lost (docs/pc-test-report.md,
"Re-reading trial"). So any sound louder than LOUD keeps a phrase open as
voice does, and the boost of what the model reads changes slowly (DECAY).

A quiet speaker after a loud one must be heard too: with that slow boost the
detector missed them, and most lost words were never read at all
(docs/pc-test-report.md, "Step 5"). So the detector has a boost of its own
that follows the speaker within seconds (VOICE_DECAY), and needs to be less
sure of a voice (VOICE). And a model may need silence on both sides of each
reading (silence_around): without it Parakeet left words out, or read nothing
at all, while SenseVoice heard songs worse with it.

A sentence end at the very edge of the sound is shown only once two readings
agree on it: a whole-sentence model ends what it reads with a period, which
the next reading, hearing more, often takes back.

Over music and noise a model writes single syllables. One alone, where the
detector heard no voice, is not shown; longer words are, as in a song.

With one sentence per line off (Settings Contract row 17), sentence ends
close nothing: lines run to a pause, or to LONG. A shown line that ends with
no words becomes an empty final, so the window lets it go.
"""

import re
import time
from pathlib import Path

import numpy as np
import sherpa_onnx

from realtime_subtitles.audio.convert import RECOGNIZER_RATE
from realtime_subtitles.recognition.engine import FINAL, PARTIAL, Pieces, RecognitionEvent

PIECE_SECONDS = 0.224  # the sound taken at a time: seven of the voice detector's 32 ms windows
READ_EVERY = 0.67  # new sound between two readings, at least, unless the model's spec gives its own: three pieces
SLOWER = 1.3  # ... or this many times what the last reading took, when that is longer
TAIL = 0.9  # a sentence closes only once the words after it are this many seconds old
NEW = 0.5  # a word newer than this may still change, so a long phrase is not cut after it
STILL = 1.2  # no new word for this many seconds, though the sound goes on, closes the line
LONG = 9.0  # a phrase with no sentence end is cut past this many seconds, unless the model's spec gives its own
RECENT = 2.3  # ... at a gap whose line shows within this many seconds of its last word, the reading's own time in it
WAIT = 1.5  # ... or, after this many seconds with no such gap, at the longest of all
HARD = 18.0  # past this, a phrase with no gap to cut at closes whole, so a reading never grows without end
LEAD = 0.5  # sound kept from before the voice starts, so its first syllable is not cut
PAUSE = 0.6  # quiet that ends a phrase
LOUD = 0.02  # a piece this loud (root mean square, before the boost) keeps a phrase open, voice or not
BACK = 0.12  # a cut lets go of the sound up to this long before the next word
TARGET, MOST, FLOOR = 0.5, 8.0, 0.03  # the boost brings the loudest recent sound to TARGET, at most MOST times
DECAY = 0.9999  # how fast the loudest recent sound is forgotten, per piece
VOICE = 0.3  # how sure of a voice the detector must be, 0 to 1 (its default is 0.5)
VOICE_DECAY, VOICE_FLOOR = 0.95, 0.01  # the detector's own boost: forgets faster, and treats less than this as noise
ENDS = "。？！.?!\u061f\u0964"
EDGE = ENDS + "，、,;；:："  # marks hidden at a partial's end until two readings agree
_WORD_START = re.compile(r"[\s\u2581\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")  # a cut goes before such a token only
_UNSPOKEN = re.compile(r"[\s。？！.?!、，,;；:：\u061f\u0964]+")


def _plain(text: str) -> str:
    """The words alone: marks, spaces and case ignored, to tell whether two readings agree."""
    return _UNSPOKEN.sub("", text).lower()


def _text(tokens: list[str]) -> str:
    return "".join(token.replace("\u2581", " ") for token in tokens)


class VoiceDetector:
    """Silero VAD over one stream: whether a voice is heard now (sherpa-onnx's detector, its phrases unused)."""

    def __init__(self, model: Path, pause: float = PAUSE):
        config = sherpa_onnx.VadModelConfig()
        config.silero_vad.model = str(model)
        config.silero_vad.threshold = VOICE
        config.silero_vad.min_silence_duration = pause
        config.silero_vad.min_speech_duration = 0.1
        config.sample_rate = RECOGNIZER_RATE
        self._vad = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=30)
        self._window = config.silero_vad.window_size
        self._pending = np.zeros(0, np.float32)
        self._peak = 0.05  # the loudest recent sound, for the detector's own boost

    def hears(self, samples: np.ndarray) -> bool:
        """samples: the sound as captured, before any boost."""
        self._peak = max(VOICE_FLOOR, self._peak * VOICE_DECAY, float(np.abs(samples).max()) if samples.size else 0.0)
        self._pending = np.concatenate([self._pending, (samples * (TARGET / self._peak)).astype(np.float32)])
        whole = len(self._pending) // self._window * self._window
        for offset in range(0, whole, self._window):
            self._vad.accept_waveform(self._pending[offset : offset + self._window])
        self._pending = self._pending[whole:]
        while not self._vad.empty():  # its phrases are not used: the engine cuts its own
            self._vad.pop()
        return self._vad.is_speech_detected()


class RereadingEngine:
    """One source's re-reading over a loaded whole-sentence model, which both sources may share.

    recognizer: a sherpa-onnx offline recognizer, or anything with its create_stream and decode_stream.
    detector: has hears(samples) -> bool, as VoiceDetector. Used from one stream's thread.
    """

    def __init__(self, recognizer, detector, source: str, spoken: str = "", read_every: float = READ_EVERY,
                 clock=time.perf_counter, silence_around: float = 0.0, long: float = LONG):
        self.pieces = Pieces(PIECE_SECONDS)
        self.rewords = True  # a partial may change what it showed: one sentence per line cuts finals only
        self._recognizer, self._detector, self._clock = recognizer, detector, clock
        self._source, self._spoken, self._read_every = source, spoken, read_every
        self.silence_around = silence_around  # seconds of silence put on each side of a reading
        self._long = long  # a phrase with no sentence end is cut past this many seconds
        self._sentences = True  # sentence ends close lines: one sentence per line
        self._peak = 0.05  # the loudest recent sound, for the boost
        self._seen = 0  # samples taken
        self._quiet = PAUSE  # seconds the sound has been quiet
        self._lead = np.zeros(0, np.float32)  # the sound just before a phrase, while there is none
        self._phrase: np.ndarray | None = None  # the sound of the phrase being spoken, from where it starts
        self._at = 0.0  # where the phrase starts on the stream's clock
        self._read_at = 0.0  # how long the phrase was at its last reading
        self._cost = 0.0  # what the last reading took
        self._whole: tuple[list[str], list[float]] | None = None  # the last reading, if the phrase is still all of it
        self._before = ""  # the open text of the last reading
        self._shown = ""  # the words a partial of this phrase shows now
        self._hears = False  # whether the detector hears a voice in the newest sound
        self._voiced = False  # ... or in any since the phrase began or was cut

    def choose(self, one_sentence: bool) -> None:
        """Whether sentence ends close lines; from the stream's thread, applied at the next reading."""
        self._sentences = one_sentence

    def accept(self, samples: np.ndarray) -> list[RecognitionEvent]:
        loud = float(np.sqrt(np.mean(np.square(samples)))) >= LOUD if samples.size else False
        self._quiet = 0.0 if loud else self._quiet + samples.size / RECOGNIZER_RATE
        self._peak = max(FLOOR, self._peak * DECAY, float(np.abs(samples).max()) if samples.size else 0.0)
        self._hears = self._detector.hears(samples)
        voice = self._hears or self._quiet < PAUSE
        samples = np.clip(samples * min(MOST, TARGET / self._peak), -1, 1).astype(np.float32)
        self._seen += samples.size
        if self._phrase is None:
            self._lead = np.concatenate([self._lead, samples])[-round(LEAD * RECOGNIZER_RATE):]
            if not voice:
                return []
            self._phrase, self._lead = self._lead, self._lead[:0]
            self._at, self._read_at, self._before, self._shown = (self._seen - self._phrase.size) / RECOGNIZER_RATE, 0.0, "", ""
            self._whole, self._voiced = None, False
        else:
            self._phrase = np.concatenate([self._phrase, samples])
        self._voiced |= self._hears
        if not voice:
            return self._close()
        long = self._phrase.size / RECOGNIZER_RATE
        if long - self._read_at < max(self._read_every, SLOWER * self._cost):
            return []
        return self._reread(long)

    def finish(self) -> list[RecognitionEvent]:
        return self._close() if self._phrase is not None else []

    def _read(self, sound: np.ndarray) -> tuple[list[str], list[float]]:
        began = self._clock()
        stream = self._recognizer.create_stream()
        silence = np.zeros(round(self.silence_around * RECOGNIZER_RATE), np.float32)
        stream.accept_waveform(RECOGNIZER_RATE, np.concatenate([silence, sound, silence]))
        self._recognizer.decode_stream(stream)
        self._cost = self._clock() - began
        tokens = list(stream.result.tokens)
        times = [min(max(0.0, at - self.silence_around), sound.size / RECOGNIZER_RATE) for at in stream.result.timestamps]
        return tokens, times + [times[-1] if times else 0.0] * (len(tokens) - len(times))

    def _event(self, kind: str, text: str, start: float, end: float) -> RecognitionEvent:
        return RecognitionEvent(kind, text, self._source, start, end, "", self._spoken)

    def _words(self, text: str) -> bool:
        """Whether a reading holds words to show."""
        return len(_plain(text)) > (0 if self._voiced else 1)

    def _close(self) -> list[RecognitionEvent]:
        """The phrase has ended: read whole, it is the line."""
        unread = self._phrase.size / RECOGNIZER_RATE - self._read_at
        tokens, times = self._whole if self._whole and unread <= PAUSE else self._read(self._phrase)
        text, end = _text(tokens).strip(), self._at + self._phrase.size / RECOGNIZER_RATE
        start = self._at + (times[0] if times else 0.0)
        self._phrase = None
        if self._words(text):
            return [self._event(FINAL, text, start, end)]
        return [self._event(FINAL, "", start, end)] if self._shown else []  # no words after all: the shown ones go

    def _reread(self, long: float) -> list[RecognitionEvent]:
        tokens, times = self._read(self._phrase)
        self._read_at, self._whole, out = long, (tokens, times), []
        if long > LONG and not _plain(_text(tokens)):  # long sound with no words, as music: only the lead is kept
            where = long - LEAD
            self._phrase, self._at, self._read_at = self._phrase[-round(LEAD * RECOGNIZER_RATE):], self._at + where, LEAD
            self._whole = None
            return out
        cut = self._cut(tokens, times, long)
        if cut:
            head = _text(tokens[:cut]).strip()
            where = max(0.0, times[cut] - BACK) if cut < len(tokens) else long
            if self._words(head):
                out.append(self._event(FINAL, head, self._at + times[0], self._at + where))
            elif self._shown:
                out.append(self._event(FINAL, "", self._at + times[0], self._at + where))
            self._voiced = self._hears  # the words after the cut may still be spoken
            self._phrase = self._phrase[round(where * RECOGNIZER_RATE):]
            self._at, self._read_at, self._shown, self._whole = self._at + where, long - where, "", None
            tokens, times = tokens[cut:], [t - where for t in times[cut:]]
        text, agreed = _text(tokens).strip(), self._before
        self._before = text
        if text.endswith(tuple(EDGE)) and _plain(agreed) != _plain(text):
            text = text.rstrip(EDGE).rstrip()  # an end at the edge of the sound: shown once two readings agree
        if self._words(text) and text != self._shown:  # unchanged text is not repeated
            out.append(self._event(PARTIAL, text, self._at + times[0], self._at + long))
            self._shown = text
        return out

    def _cut(self, tokens: list[str], times: list[float], long: float) -> int:
        """How many of the reading's tokens close as a line now; 0 for none."""
        cut = 0
        if self._sentences:
            agreed = _plain(self._before)
            for i in range(len(tokens) - 1):
                mark = tokens[i].strip()[-1:]
                if mark and mark in ENDS and times[i + 1] < long - TAIL and agreed.startswith(_plain(_text(tokens[: i + 1]))):
                    cut = i + 1
        if cut:
            return cut
        words = [at for at, token in zip(times, tokens) if _plain(token)]
        if words and long - words[-1] > STILL and _plain(self._before) == _plain(_text(tokens)):
            return len(tokens)
        if long <= self._long:
            return 0
        gaps = [(times[i + 1] - times[i], i + 1) for i in range(len(tokens) - 1) if _WORD_START.match(tokens[i + 1])]
        oldest = long - max(RECENT - self._cost, NEW + 0.8)  # however slow the reading, some gap must do
        recent = [(gap, i) for gap, i in gaps if oldest < times[i - 1] < long - NEW]
        if recent:
            return max(recent)[1]
        if long < self._long + WAIT:
            return 0
        gaps = [(gap, i) for gap, i in gaps if long * 0.35 < times[i - 1] < long - TAIL]
        if gaps:
            return max(gaps)[1]
        return len(tokens) if long > HARD else 0  # no gap to cut at: whole, once it is very long
