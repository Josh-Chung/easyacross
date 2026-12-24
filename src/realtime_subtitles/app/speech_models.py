"""The app's speech models (issue #2, docs/more-languages-prd.md F5).

The models share the work: one for English and Chinese, two re-read ones for
the languages they hear best, and one for the rest (models.for_spoken). Each
is loaded when a source first needs it, on a thread of its
own, then kept until the app quits, since loading takes seconds -- minutes
from a slow drive. Nothing waits for a load: an engine is a Future, and a
stream takes it up once it is there (pipeline/stream_worker.py). One model
loads at a time; two at once from one drive would only slow each other.

Whether a model is on this PC is found at once, by its files' sizes; every
byte is checked as it loads (RE5). A re-read model's helper, the voice
detector, is looked for and checked with it: a ModelNotReady names the model,
and its download fetches the helper too.
"""

import threading
from concurrent.futures import Future
from typing import Callable

from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.sherpa_engine import EngineMaker


def _problems(spec: models.ModelSpec, check: Callable) -> list[str]:
    """What check finds wrong with the model's files and its helper's."""
    return [found for one in models.with_helpers(spec) for found in check(one, models.model_dir(one))]


class SpeechModels:
    """use(), engine() and missing() return at once. use() and engine() are called from the session thread only."""

    def __init__(self, on_unusable: Callable[[ModelNotReady], None] = lambda found: None):
        self._on_unusable = on_unusable  # from a loading thread: the full check found a file wrong
        self._settings: tuple[int, float] = ()  # what the models are loaded with: threads, line-closing silence
        self._makers: dict[str, Future] = {}  # by model: its EngineMaker, there or still loading
        self._one_at_a_time = threading.Lock()

    def use(self, threads: int, line_closing_silence: float) -> None:
        """What a session about to start asks for. A loaded model keeps its own, so other ones let it go first --
        two copies at once would double the memory -- and it loads again when it is needed."""
        if (threads, line_closing_silence) != self._settings:
            for maker in self._makers.values():
                maker.cancel()  # one whose load has not begun
            self._makers.clear()
            self._settings = (threads, line_closing_silence)

    def engine(self, source: str, spoken: str) -> Future:
        """A fresh engine for what a source speaks, once its model is loaded; loading starts now if it must."""
        spec, language = models.for_spoken(spoken)
        maker = self._makers.get(spec.key)
        if maker is None or (maker.done() and maker.exception() is not None):  # never loaded, or it failed
            maker = self._makers[spec.key] = Future()
            threading.Thread(target=self._load, args=(spec, maker, *self._settings), name="speech-model", daemon=True).start()
        engine: Future = Future()

        def hand_over(loaded: Future) -> None:
            try:
                engine.set_result(loaded.result()(source, language))
            except Exception as error:  # the stream that waits for it stops, with a notice
                engine.set_exception(error)

        maker.add_done_callback(hand_over)
        return engine

    def _load(self, spec: models.ModelSpec, maker: Future, threads: int, line_closing_silence: float) -> None:
        with self._one_at_a_time:
            if not maker.set_running_or_notify_cancel():
                return
            try:
                folder = models.model_dir(spec)
                if problems := _problems(spec, models.check_files):
                    raise ModelNotReady(spec, folder, problems)
                loaded = EngineMaker(spec.key, threads, line_closing_silence)
            except Exception as error:
                maker.set_exception(error)
                if isinstance(error, ModelNotReady):
                    self._on_unusable(error)
                return
        maker.set_result(loaded)

    def missing(self, spoken: str) -> ModelNotReady | None:
        """The model for what a source speaks, if its files are not all on this PC. From any thread; a model
        already loaded or loading is never looked for, since its drive may be asleep."""
        spec, _ = models.for_spoken(spoken)
        maker = self._makers.get(spec.key)
        if maker is not None and not (maker.done() and maker.exception() is not None):
            return None
        problems = _problems(spec, models.quick_check)
        return ModelNotReady(spec, models.model_dir(spec), problems) if problems else None
