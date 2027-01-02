"""Holds the natural English voice for the app (docs/natural-voice.md F2, F3, F5): whether it may read a text, whether
its files are on this PC, loading it when the
first reading is near, and letting go of it after ten minutes without one.

On a PC too slow for it, it rests for ten minutes, then tries again. The log gets times and kinds of errors, never the
text (B1).
"""

import threading
import time
from typing import Callable

from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.app.model_folder import remove_model
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.recognition import models
from realtime_subtitles.speech.english_words import is_for_it
from realtime_subtitles.speech.natural_voice import NaturalVoice, Saying
from realtime_subtitles.speech.voices import Sound
from realtime_subtitles.translation.languages import ENGLISH, same_language

KEEP_SECONDS = 600.0
SLOW_READINGS = 3  # this many readings in a row it could not keep up with, and it rests
REST_SECONDS = 600.0  # then one more such reading is enough
NOT_DOWNLOADED, READY, TOO_SLOW = "not downloaded", "ready", "too slow"


def load_voice() -> NaturalVoice:
    """The voice, its files checked against their pins first (RE5); raises ModelNotReady."""
    spec = models.voice_model()
    folder = models.model_dir(spec)
    if problems := models.check_files(spec, folder):
        raise ModelNotReady(spec, folder, problems)
    return NaturalVoice(*(spec.path_of(folder, role) for role in ("model", "voices", "words", "tokens")))


class NaturalEnglish:
    """One for the whole app. sounds() and speak() are called from the reader's threads, the rest from any."""

    def __init__(self, on: bool, load: Callable[[], NaturalVoice] = load_voice, keep_for: float = KEEP_SECONDS):
        self.on = on  # the setting
        self.in_session: Callable[[], bool] = lambda: False  # whether subtitles are made now
        self._load, self._keep_for = load, keep_for
        self._lock = threading.RLock()  # held while it loads or speaks
        self._voice: NaturalVoice | None = None
        self._letting_go: threading.Timer | None = None
        self._damaged: ModelNotReady | None = None  # found by the full check, though the sizes are right
        self._slow, self._rests_until = 0, 0.0
        self._preparing = False

    def missing(self) -> ModelNotReady | None:
        """Its files, if they are not all on this PC: a quick look, by size."""
        if self._damaged is not None or self._voice is not None:
            return self._damaged
        spec = models.voice_model()
        folder = models.model_dir(spec)
        problems = models.quick_check(spec, folder)
        return ModelNotReady(spec, folder, problems) if problems else None

    def state(self) -> str:
        return NOT_DOWNLOADED if self.missing() else TOO_SLOW if time.monotonic() < self._rests_until else READY

    @staticmethod
    def is_for(text: str, language: str) -> bool:
        return same_language(ENGLISH, language) and is_for_it(text)

    def reads(self, text: str, language: str) -> bool:
        """Whether it reads this text now."""
        return self.on and self.is_for(text, language) and self.state() == READY

    def downloaded(self) -> None:
        """Its files were fetched again: look at them afresh."""
        self._damaged = None

    def sounds(self, sentence: str, spell_unknown: bool) -> str | None:
        return self._with_voice(lambda voice: voice.sounds(sentence, spell_unknown))

    def speak(self, saying: Saying, ahead: float) -> tuple[Sound, float]:
        return self._with_voice(lambda voice: voice.speak(saying, ahead))

    def prepare(self, text: str, language: str) -> None:
        """A click may come: load it meanwhile, if it would read this. Returns at once."""
        if self._voice is None and not self._preparing and self.reads(text, language):
            self._preparing = True
            threading.Thread(target=self._prepare, name="natural-voice-load", daemon=True).start()

    def _prepare(self) -> None:
        try:
            self._with_voice(lambda voice: None)
        except Exception as error:  # the reading meets it again, and goes on with Windows' voice
            log_event("natural_voice_failed", error=type(error).__name__)
        finally:
            self._preparing = False

    def kept_up(self, well: bool) -> None:
        """How a reading went: one it kept up with clears the ones before, which a busy moment may have slowed. Beside
        a session a slow one says nothing of the PC alone, so it does not count."""
        self._slow = 0 if well else self._slow + (not self.in_session())
        if self._slow >= SLOW_READINGS:
            self._slow, self._rests_until = SLOW_READINGS - 1, time.monotonic() + REST_SECONDS
        if not well:
            log_event("natural_voice_slow", readings=self._slow)

    def _with_voice(self, ask: Callable):
        with self._lock:
            self._cancel_letting_go()
            try:
                if self._voice is None:
                    began = time.perf_counter()
                    self._voice = self._load()
                    log_event("natural_voice_loaded", ms=round((time.perf_counter() - began) * 1000))
                return ask(self._voice)
            except ModelNotReady as damaged:
                self._damaged = damaged
                raise
            finally:
                self._letting_go = threading.Timer(self._keep_for, self.close)
                self._letting_go.daemon = True
                self._letting_go.start()

    def _cancel_letting_go(self) -> None:
        if self._letting_go is not None:
            self._letting_go.cancel()
            self._letting_go = None

    def close(self) -> None:
        """Let go of the voice and its memory, once it has finished what it is saying."""
        with self._lock:
            self._voice = None
            self._cancel_letting_go()

    def delete(self) -> bool:
        """Its files leave this PC; whether all of them did."""
        self.close()
        self._damaged = None
        return remove_model(models.voice_model())
