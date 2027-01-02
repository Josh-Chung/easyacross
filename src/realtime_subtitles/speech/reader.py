"""One reading at a time (docs/read-aloud.md, F1 and F2).

read(), stop() and refresh() return at once: the work runs on a thread of its
own. The text is cut into pieces of a sentence or so, and each is made into
sound while the one before it plays, so a long text starts as fast as a short
one. English goes sentence by sentence to the natural voice, where the app has
it (docs/natural-voice.md F3), and to Windows' voice where that cannot say a
word. The natural one works aside, so a stop is silent at once although a part
may take it two seconds. A reading always ends in one place: the output is let go of, then the
sources are told (pipeline/own_voice.py), then the buttons, however it ended.
"""

import re
import threading
import time
from functools import partial
from typing import Callable, Hashable, Iterator

from realtime_subtitles.audio.core_audio import com_apartment
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.speech.english_words import sentences
from realtime_subtitles.speech.natural_voice import Saying
from realtime_subtitles.speech.player import WaveOut
from realtime_subtitles.speech.voices import Sound, Voice, WindowsVoices, voice_for

PIECE = 300  # characters, at most
FULL_ENOUGH = 60  # a piece this long ends with its sentence
AHEAD = 2  # pieces handed to the player at a time: one playing, one to follow without a gap
POLL_SECONDS = 0.02
STUCK_SECONDS = 5.0  # past its length, a sound that has not ended never will: its output is gone
FIRST_PATIENCE_SECONDS = 12.0  # of silence, and Windows' voice reads: loading and a first part took 8.0 (2027-01-03)
PATIENCE_SECONDS = 8.0  # the same once it has begun to speak
SILENCE_SECONDS, SILENCE_SHARE = 2.0, 0.25  # so much silence between its sounds, and that much of its speech: too slow
_SENTENCE = re.compile(r".+?(?:[.!?]+(?=\s)|[。！？；\n])\s*|.+", re.DOTALL)

FINISHED, STOPPED, FAILED = "finished", "stopped", "failed"


def pieces(text: str) -> Iterator[str]:
    """text in order, whole, in pieces that end with a sentence where they can."""
    piece = ""
    for sentence in _SENTENCE.findall(text):
        if piece and (len(piece) >= FULL_ENOUGH or len(piece) + len(sentence) > PIECE):
            yield piece
            piece = ""
        piece += sentence
        while len(piece) > PIECE:  # one long sentence: at its last space, or anywhere
            cut = piece.rfind(" ", 1, PIECE) + 1 or PIECE
            yield piece[:cut]
            piece = piece[cut:]
    if piece:
        yield piece


class _Stopped(Exception):
    """The reading was stopped while its next sound was being made."""


class _TooLate(Exception):
    """The natural voice is still silent, and the user has waited long enough."""


class Reader:
    """Asked from the GUI thread; changed, failed and voices_changed are called from its own threads."""

    def __init__(self, own_voice: OwnVoice, changed: Callable[[Hashable | None], None], failed: Callable[[], None],
                 voices=None, open_player: Callable[[Sound], WaveOut] = WaveOut, natural=None):
        """natural: the app's NaturalEnglish; without one, Windows' voices read everything. changed(key): that text is being read, told again when it is first heard; changed(None): none is. A caller that hears of it later looks at key."""
        self._own_voice, self._changed, self._failed = own_voice, changed, failed
        self._voices, self._open_player, self._natural = voices or WindowsVoices(), open_player, natural
        self.voices_changed: Callable[[], None] = lambda: None
        self._installed: tuple[list[Voice], str] = ([], "")
        self._lock = threading.Lock()
        self.key: Hashable | None = None  # the text being read now
        self.silent = False  # a reading has begun, and nothing is heard of it yet
        self._stop: threading.Event | None = None  # the newest reading's, while it runs
        self._thread: threading.Thread | None = None

    def voice_for(self, language: str) -> Voice | None:
        """As of the last refresh()."""
        return voice_for(language, *self._installed)

    def refresh(self) -> None:
        """Look again which voices Windows has; voices_changed() follows."""
        threading.Thread(target=self._look, name="voices", daemon=True).start()

    def _look(self) -> None:
        try:
            with com_apartment():
                self._installed = self._voices.installed()
        except Exception as error:  # no speech in this Windows: no voice, so the buttons stay gray
            self._installed = ([], "")
            log_event("voices_failed", error=type(error).__name__)
        self.voices_changed()

    def read(self, key: Hashable, text: str, language: str, slowly: bool) -> None:
        """Read text aloud; one being read stops first. key is the caller's name for it."""
        stop = threading.Event()
        with self._lock:
            if self._stop is not None:
                self._stop.set()
            before, self._stop = self._thread, stop
            self._thread = threading.Thread(target=self._run, args=(before, stop, text, language, slowly),
                                            name="read-aloud", daemon=True)
            self.key, self.silent = key, True
            self._thread.start()
        self._changed(key)

    def stop(self) -> None:
        """Stop what is being read, if anything is."""
        with self._lock:
            if self._stop is not None:
                self._stop.set()

    def close(self) -> None:
        """At quit: stop, and wait until the output is let go of."""
        self.stop()
        if self._thread is not None:
            self._thread.join(STUCK_SECONDS)

    def _run(self, before: threading.Thread | None, stop: threading.Event, text: str, language: str,
             slowly: bool) -> None:
        if before is not None:
            before.join()  # the sources are told that one voice ended before the next speaks
        began, outcome = time.monotonic(), FAILED
        try:
            with com_apartment():
                outcome = self._read(stop, text, language, slowly, began)
        except _Stopped:
            outcome = STOPPED
        except Exception as error:  # the voice or the output: never a crash, always a word
            log_event("reading_failed", error=type(error).__name__)
        log_event("reading_ended", outcome=outcome, ms=round((time.monotonic() - began) * 1000))
        with self._lock:
            newest = self._stop is stop
            if newest:
                self._stop = self.key = None
                self.silent = False
        if newest:
            self._changed(None)
        if outcome == FAILED:
            self._failed()

    def _read(self, stop: threading.Event, text: str, language: str, slowly: bool, began: float) -> str:
        player, like, ends = None, None, 0.0  # ends: when what was handed over should have been played
        try:
            for sound in self._sounds(stop, text, language, slowly, lambda: ends - time.monotonic()):
                if stop.is_set():
                    return STOPPED
                if player is not None and like != (sound.rate, sound.channels, sound.bits):  # the other voice
                    if not self._wait_until_fewer(1, player, stop, ends):
                        return STOPPED
                    player.close()
                    player = self._open_player(sound)
                if player is None:
                    player = self._open_player(sound)
                    self._own_voice.speaks()
                    log_event("reading_started", language=language, slowly=int(slowly),
                              ms=round((time.monotonic() - began) * 1000))
                like = sound.rate, sound.channels, sound.bits
                if not self._wait_until_fewer(AHEAD, player, stop, ends):
                    return STOPPED
                player.play(sound.samples)
                self._heard(stop)
                ends = max(ends, time.monotonic()) + sound.seconds
            return FINISHED if player is None or self._wait_until_fewer(1, player, stop, ends) else STOPPED
        finally:
            if player is not None:
                player.close()
            self._own_voice.ended()

    def _heard(self, stop: threading.Event) -> None:
        with self._lock:
            first = self.silent and self._stop is stop
            if first:
                self.silent = False
                key = self.key
        if first:
            self._changed(key)

    def _sounds(self, stop: threading.Event, text: str, language: str, slowly: bool, ahead: Callable[[], float]) -> Iterator[Sound]:
        """text as sound, whole and in order, each sentence by the voice that can say it. ahead(): seconds of sound
        still to be played; below zero, the silence since. Only silence the user hears says that the PC is too slow:
        a short sentence takes as long to make as it lasts, and is heard without a gap."""
        voice = voice_for(language, *self._voices.installed())
        natural = self._natural if self._natural is not None and self._natural.reads(text, language) else None
        if voice is None and natural is None:
            raise OSError("no voice for this language")
        self._own_voice.coming()
        made = lasted = silence = 0.0

        def latest(patience: float) -> float:
            return time.monotonic() + max(0.0, ahead()) + patience if voice is not None else float("inf")

        patient_until = latest(FIRST_PATIENCE_SECONDS)  # counted from the click, loading and all
        for sentence in sentences(text) if natural is not None else ():
            try:
                sounds = self._aside(stop, partial(natural.sounds, sentence, voice is None), patient_until)
                saying = Saying(sounds or "", slowly)
                while saying.rest:
                    sound, seconds = self._aside(stop, partial(natural.speak, saying, max(0.0, ahead())), patient_until)
                    silence += max(0.0, -ahead()) if lasted else 0.0
                    made, lasted = made + seconds, lasted + sound.seconds
                    yield sound
                    patient_until = latest(PATIENCE_SECONDS)
            except _Stopped:
                raise
            except _TooLate:
                natural.kept_up(False)
                break
            except Exception as error:  # Windows' voice reads from this sentence on: twice is better than never
                log_event("natural_voice_failed", error=type(error).__name__)
                break
            if sounds is None:
                yield from self._by_windows(sentence, voice, slowly)
            text = text[len(sentence):]
        else:
            if made:  # one heard again, from memory, says nothing of the PC
                natural.kept_up(silence <= max(SILENCE_SECONDS, SILENCE_SHARE * lasted))
        yield from self._by_windows(text, voice, slowly)

    def _by_windows(self, text: str, voice: Voice | None, slowly: bool) -> Iterator[Sound]:
        for piece in pieces(text):
            if voice is None:
                raise OSError("no voice for this language")
            yield self._voices.speak(piece, voice, slowly)

    @staticmethod
    def _aside(stop: threading.Event, work: Callable, latest: float):
        """What work() gives, made on a thread of its own, so that a stop does not wait for it, nor anyone past latest."""
        done, result = threading.Event(), []

        def run() -> None:
            try:
                result.append((work(), None))
            except Exception as error:
                result.append((None, error))
            finally:
                done.set()

        threading.Thread(target=run, name="natural-voice", daemon=True).start()
        while not done.wait(POLL_SECONDS):
            if stop.is_set():
                raise _Stopped
            if time.monotonic() > latest:
                raise _TooLate
        value, error = result[0]
        if error is not None:
            raise error
        return value

    @staticmethod
    def _wait_until_fewer(count: int, player, stop: threading.Event, ends: float) -> bool:
        """Until fewer than count pieces wait to be played; False once stopped."""
        while player.waiting() >= count:
            if time.monotonic() > ends + STUCK_SECONDS:
                raise OSError("the output plays no more")
            if stop.wait(POLL_SECONDS):
                return False
        return not stop.is_set()
