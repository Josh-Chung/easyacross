"""Holds the screen's reader for the app (docs/screen-lookup.md F2, F4): says whether its models are on this PC,
loads them at the first picture, and lets go of them, and their memory, a minute after the last one.

The log gets a picture's size, how many lines were found and the time; never the text or the picture (B1).
"""

import threading
import time
from typing import Callable

import numpy as np

from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.lookup.lines_into_text import into_text
from realtime_subtitles.lookup.screen_reader import ScreenReader
from realtime_subtitles.recognition import models

KEEP_SECONDS = 60.0


def _problems(check: Callable) -> list[str]:
    return [found for spec in models.screen_models() for found in check(spec, models.model_dir(spec))]


def load_reader() -> ScreenReader:
    """The reader, its files checked against their pins first (RE5); raises ModelNotReady."""
    finder, reader = models.screen_models()
    if problems := _problems(models.check_files):
        raise ModelNotReady(reader, models.model_dir(reader), problems)
    folder = models.model_dir(reader)
    return ScreenReader(finder.path_of(models.model_dir(finder), "finder"), reader.path_of(folder, "reader"),
                        reader.path_of(folder, "characters"))


class ScreenText:
    """read() is called from one thread, missing() and close() from any."""

    def __init__(self, load: Callable[[], ScreenReader] = load_reader, keep_for: float = KEEP_SECONDS):
        self._load, self._keep_for = load, keep_for
        self._lock = threading.Lock()  # guards the two below
        self._reader: ScreenReader | None = None
        self._letting_go: threading.Timer | None = None

    def missing(self) -> ModelNotReady | None:
        """The models, if their files are not all on this PC: a quick look, by size."""
        if self._reader is not None:
            return None
        reader = models.screen_models()[1]
        problems = _problems(models.quick_check)
        return ModelNotReady(reader, models.model_dir(reader), problems) if problems else None

    def read(self, picture: np.ndarray) -> str:
        """The text in the picture; "" when there is none. Raises what loading or reading raised."""
        began = time.perf_counter()
        with self._lock:
            reader, self._reader = self._reader, None  # taken while it reads, so nothing lets go of it meanwhile
            if self._letting_go is not None:
                self._letting_go.cancel()
        loaded = reader is None
        lines = []
        outcome = "failed"
        try:
            reader = reader or self._load()
            lines = reader.read(picture)
            outcome = "read" if lines else "no text"
        finally:
            log_event("screen_read", outcome=outcome, width=picture.shape[1], height=picture.shape[0],
                      lines=len(lines), loaded=int(loaded), ms=round((time.perf_counter() - began) * 1000))
            with self._lock:
                self._reader = reader
                self._letting_go = threading.Timer(self._keep_for, self.close)
                self._letting_go.daemon = True
                self._letting_go.start()
        return into_text(lines)

    def close(self) -> None:
        """Let go of the models."""
        with self._lock:
            self._reader = None
            if self._letting_go is not None:
                self._letting_go.cancel()
                self._letting_go = None
