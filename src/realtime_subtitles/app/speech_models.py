"""The app's speech models (issue #2, docs/more-languages-prd.md F5).

The models share the work: one for English and Chinese, two re-read ones for
the languages they hear best, and one for the rest (models.for_spoken). Each
is loaded when a source needs it, on a thread of its own. Nothing waits for
a load: an engine is a Future, and a stream takes it up once it is there
(pipeline/stream_worker.py). One model loads at a time; two at once from one
drive would only slow each other.

A model is kept while either source's last choice needs it, also between
sessions and while that source is off, since loading takes seconds --
minutes from a slow drive. One that neither needs is let go, and the next
load waits until it has left the memory: two models are the most at once, so
the app stays near its memory target (Josh, 2026-12-25). SenseVoice is told
its language as it loads, so Japanese and Korean are two models here.

Whether a model is on this PC is found at once, by its files' sizes; every
byte is checked as it loads (RE5). A re-read model's helper, the voice
detector, is looked for and checked with it: a ModelNotReady names the model,
and its download fetches the helper too.
"""

import threading
import time
import weakref
from concurrent.futures import Future
from typing import Callable

from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.sherpa_engine import EngineMaker


GONE_SECONDS = 5.0  # the longest a load waits for a model let go: its stream is closing its last line


def _copy(spec: models.ModelSpec, language: str) -> tuple[str, str]:
    """Which loaded copy hears it: the model, and the language if it is told that as it loads."""
    return spec.key, language if spec.told_at_load else ""


def _problems(spec: models.ModelSpec, check: Callable) -> list[str]:
    """What check finds wrong with the model's files and its helper's."""
    return [found for one in models.with_helpers(spec) for found in check(one, models.model_dir(one))]


class SpeechModels:
    """use(), engine() and missing() return at once. use(), engine() and release() are called from the session thread only."""

    def __init__(self, on_unusable: Callable[[ModelNotReady], None] = lambda found: None):
        self._on_unusable = on_unusable  # from a loading thread: the full check found a file wrong
        self._settings: tuple[int, float] = ()  # what the models are loaded with: threads, line-closing silence
        self._makers: dict[tuple[str, str], Future] = {}  # by copy: its EngineMaker, there or still loading
        self._one_at_a_time = threading.Lock()
        self._needs: dict[str, tuple[str, str]] = {}  # by source: the copy for what it was last told is spoken
        self._leaving: list[weakref.ref] = []  # recognizers let go, which an engine may hold a moment longer

    def use(self, threads: int, line_closing_silence: float) -> None:
        """What a session about to start asks for. A loaded model keeps its own, so other ones let it go first --
        two copies at once would double the memory -- and it loads again when it is needed."""
        if (threads, line_closing_silence) != self._settings:
            for maker in self._makers.values():
                maker.cancel()  # one whose load has not begun
            self._makers.clear()
            self._settings = (threads, line_closing_silence)

    def engine(self, source: str, spoken: str, lighter: bool = False) -> Future:
        """A fresh engine for what a source speaks, once its model is loaded; loading starts now if it must.
        lighter: the model of many languages hears it (app/two_models.py)."""
        spec, language = models.for_spoken(spoken, lighter)
        copy = self._needs[source] = _copy(spec, language)
        self._let_go()
        maker = self._makers.get(copy)
        if maker is None or (maker.done() and maker.exception() is not None):  # never loaded, or it failed
            maker = self._makers[copy] = Future()
            threading.Thread(target=self._load, args=(spec, copy, maker, *self._settings), name="speech-model", daemon=True).start()
        engine: Future = Future()

        def hand_over(loaded: Future) -> None:
            try:
                engine.set_result(loaded.result()(source, language))
            except Exception as error:  # the stream that waits for it stops, with a notice
                engine.set_exception(error)

        maker.add_done_callback(hand_over)
        return engine

    def release(self, source: str) -> None:
        """A source that is off needs no model any more, until it asks for an engine again."""
        self._needs.pop(source, None)
        self._let_go()

    def _let_go(self) -> None:
        """Every model neither source needs."""
        for copy in set(self._makers) - set(self._needs.values()):
            maker = self._makers.pop(copy)
            if maker.done() and not maker.cancelled() and maker.exception() is None:
                self._leaving.append(weakref.ref(maker.result().recognizer))

    def _wait_until_gone(self) -> None:
        deadline = time.monotonic() + GONE_SECONDS
        while any(left() is not None for left in self._leaving) and time.monotonic() < deadline:
            time.sleep(0.05)
        for left in [left for left in self._leaving if left() is None]:  # in place: the session thread may add one
            self._leaving.remove(left)

    def _load(self, spec: models.ModelSpec, copy: tuple[str, str], maker: Future, threads: int,
              line_closing_silence: float) -> None:
        with self._one_at_a_time:
            if self._makers.get(copy) is not maker:
                return  # let go before its turn came: no source waits for it any more
            self._wait_until_gone()
            if not maker.set_running_or_notify_cancel():
                return
            try:
                folder = models.model_dir(spec)
                if problems := _problems(spec, models.check_files):
                    raise ModelNotReady(spec, folder, problems)
                loaded = EngineMaker(spec.key, threads, line_closing_silence, copy[1])
            except Exception as error:
                maker.set_exception(error)
                if isinstance(error, ModelNotReady):
                    self._on_unusable(error)
                return
        maker.set_result(loaded)

    def missing(self, spoken: str, lighter: bool = False) -> ModelNotReady | None:
        """The model for what a source speaks, if its files are not all on this PC. From any thread; a model
        already loaded or loading is never looked for, since its drive may be asleep."""
        spec, language = models.for_spoken(spoken, lighter)
        maker = self._makers.get(_copy(spec, language))
        if maker is not None and not (maker.done() and maker.exception() is not None):
            return None
        problems = _problems(spec, models.quick_check)
        return ModelNotReady(spec, models.model_dir(spec), problems) if problems else None
