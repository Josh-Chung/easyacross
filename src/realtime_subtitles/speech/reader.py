"""One reading at a time (docs/read-aloud.md, F1 and F2).

read(), stop() and refresh() return at once: the work runs on a thread of its
own. The text is cut into pieces of a sentence or so, and each is made into
sound while the one before it plays, so a long text starts as fast as a short
one. A reading always ends in one place: the output is let go of, then the
sources are told (pipeline/own_voice.py), then the buttons, however it ended.
"""

import re
import threading
import time
from typing import Callable, Hashable, Iterator

from realtime_subtitles.audio.core_audio import com_apartment
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.speech.player import WaveOut
from realtime_subtitles.speech.voices import Sound, Voice, WindowsVoices, voice_for

PIECE = 300  # characters, at most
FULL_ENOUGH = 60  # a piece this long ends with its sentence
AHEAD = 2  # pieces handed to the player at a time: one playing, one to follow without a gap
POLL_SECONDS = 0.02
STUCK_SECONDS = 5.0  # past its length, a sound that has not ended never will: its output is gone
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


class Reader:
    """Asked from the GUI thread; changed, failed and voices_changed are called from its own threads."""

    def __init__(self, own_voice: OwnVoice, changed: Callable[[Hashable | None], None], failed: Callable[[], None],
                 voices=None, open_player: Callable[[Sound], WaveOut] = WaveOut):
        """changed(key): that text is being read; changed(None): none is. A caller that hears of it later looks at key."""
        self._own_voice, self._changed, self._failed = own_voice, changed, failed
        self._voices, self._open_player = voices or WindowsVoices(), open_player
        self.voices_changed: Callable[[], None] = lambda: None
        self._installed: tuple[list[Voice], str] = ([], "")
        self._lock = threading.Lock()
        self.key: Hashable | None = None  # the text being read now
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
            self.key = key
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
        except Exception as error:  # the voice or the output: never a crash, always a word
            log_event("reading_failed", error=type(error).__name__)
        log_event("reading_ended", outcome=outcome, ms=round((time.monotonic() - began) * 1000))
        with self._lock:
            newest = self._stop is stop
            if newest:
                self._stop = self.key = None
        if newest:
            self._changed(None)
        if outcome == FAILED:
            self._failed()

    def _read(self, stop: threading.Event, text: str, language: str, slowly: bool, began: float) -> str:
        voice = voice_for(language, *self._voices.installed())
        if voice is None:
            raise OSError("no voice for this language")
        self._own_voice.coming()
        player, ends = None, 0.0  # when what was handed over should have been played
        try:
            for piece in pieces(text):
                if stop.is_set():
                    return STOPPED
                sound = self._voices.speak(piece, voice, slowly)
                if player is None:
                    player = self._open_player(sound)
                    self._own_voice.speaks()
                    log_event("reading_started", language=language, slowly=int(slowly),
                              ms=round((time.monotonic() - began) * 1000))
                if not self._wait_until_fewer(AHEAD, player, stop, ends):
                    return STOPPED
                player.play(sound.samples)
                ends = max(ends, time.monotonic()) + sound.seconds
            return FINISHED if player is None or self._wait_until_fewer(1, player, stop, ends) else STOPPED
        finally:
            if player is not None:
                player.close()
            self._own_voice.ended()

    @staticmethod
    def _wait_until_fewer(count: int, player, stop: threading.Event, ends: float) -> bool:
        """Until fewer than count pieces wait to be played; False once stopped."""
        while player.waiting() >= count:
            if time.monotonic() > ends + STUCK_SECONDS:
                raise OSError("the output plays no more")
            if stop.wait(POLL_SECONDS):
                return False
        return not stop.is_set()
