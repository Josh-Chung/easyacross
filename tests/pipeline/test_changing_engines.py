"""A stream whose speech model arrives late, or changes while it listens (issue #2, PRD F5 and F6)."""

import queue
import time
import weakref
from concurrent.futures import Future

import numpy as np
import pytest

from realtime_subtitles.audio.devices import INPUT, LOOPBACK
from realtime_subtitles.pipeline.session import Session, StreamPlan
from realtime_subtitles.pipeline.stream_worker import LISTENING, LOADING, READY, STOPPED, StreamNotice, StreamWorker
from realtime_subtitles.recognition.engine import FINAL, MICROPHONE, PARTIAL, PC_AUDIO, Pieces, RecognitionEvent
from tests.pipeline.test_session import ClockEngine, Devices, Switches
from tests.pipeline.test_stream_worker import LEVEL, RATE, FakeStream, GapStream, Opener, RecordingEngine, Tap, device, drain

NEVER = (1e9, 1e9)  # a GapStream without its gap


def playing(source, started) -> Opener:
    """A device on the real clock, sounding all the time."""
    return Opener(GapStream(LOOPBACK if source == PC_AUDIO else INPUT, started, NEVER))


def kinds(items) -> list[str]:
    return [item.kind for item in items if isinstance(item, StreamNotice)]


class Speaking(RecordingEngine):
    """Shows a sentence while it hears, and closes it when it finishes; its clock begins with its first audio."""

    def __init__(self, text, source=PC_AUDIO):
        super().__init__()
        self._text, self._source = text, source

    def _event(self, kind):
        return RecognitionEvent(kind, self._text, self._source, 0.0, self.heard().size / RATE, "zh")

    def accept(self, samples):
        super().accept(samples)
        return [self._event(PARTIAL)]

    def finish(self):
        super().finish()
        return [self._event(FINAL)] if self.samples else []


def test_a_stream_listens_at_once_and_hears_from_the_moment_its_model_is_loaded():
    started, out, tap, loading = time.monotonic(), queue.Queue(), Tap(), Future()
    worker = StreamWorker(PC_AUDIO, playing(PC_AUDIO, started), loading, out, tap=tap)
    worker.start(started)
    time.sleep(0.6)
    waiting = drain(out)
    engine = Speaking("你好")
    loading.set_result(engine)
    loaded_at = time.monotonic() - started
    time.sleep(0.8)
    worker.stop()
    stopped_at = time.monotonic() - started
    items = drain(out)
    assert sorted(kinds(waiting)) == sorted([LOADING, LISTENING]) and kinds(items) == [READY]
    assert tap.contiguous_from(0)  # the audio file has what was said while it loaded, too
    sound = np.count_nonzero(engine.heard()) / RATE
    assert sound == pytest.approx(stopped_at - loaded_at, abs=0.25)  # the subtitles begin here
    final = next(item for item in items if getattr(item, "kind", "") == FINAL)
    assert final.end == pytest.approx(stopped_at, abs=0.15)  # on the session's clock


def test_a_model_that_is_already_there_is_never_announced_as_loading():
    out = queue.Queue()
    worker = StreamWorker(MICROPHONE, Opener(FakeStream(device(INPUT, 1))), RecordingEngine(), out)
    worker.start(time.monotonic())
    time.sleep(0.2)
    worker.stop()
    assert kinds(drain(out)) == [LISTENING]


def test_stop_answers_while_the_model_loads():
    worker = StreamWorker(MICROPHONE, Opener(FakeStream(device(INPUT, 1))), Future(), queue.Queue())
    worker.start(time.monotonic())
    time.sleep(0.2)
    asked = time.monotonic()
    worker.stop()
    assert time.monotonic() - asked < 0.5


def test_a_model_that_fails_to_load_stops_its_stream_with_a_notice():
    stream, loading, out = FakeStream(device(INPUT, 1)), Future(), queue.Queue()
    worker = StreamWorker(MICROPHONE, Opener(stream), loading, out)
    worker.start(time.monotonic())
    loading.set_exception(OSError("the model file is gone"))
    time.sleep(0.4)
    assert kinds(drain(out))[-1] == STOPPED and stream.closed
    worker.stop()


def test_another_engine_closes_the_open_sentence_and_hears_all_that_follows():
    started, out, tap = time.monotonic(), queue.Queue(), Tap()
    first, second = Speaking("第一句话"), Speaking("La deuxième phrase")
    worker = StreamWorker(PC_AUDIO, playing(PC_AUDIO, started), first, out, tap=tap)
    worker.start(started)
    time.sleep(0.8)
    worker.change_engine(second)
    time.sleep(0.8)
    worker.stop()
    items = drain(out)
    order = [(item.kind, getattr(item, "text", "")) for item in items if item.kind in (LOADING, READY, FINAL)]
    assert order == [(FINAL, "第一句话"), (LOADING, ""), (READY, ""), (FINAL, "La deuxième phrase")]
    given = sum(samples.size for _, _, samples in tap.pieces)
    heard = np.count_nonzero(first.heard()) + np.count_nonzero(second.heard())
    sounded = sum(np.count_nonzero(samples) for _, _, samples in tap.pieces)
    assert first.finished and heard == sounded and tap.contiguous_from(0) and given >= sounded  # nothing lost between
    finals = [item for item in items if item.kind == FINAL]
    assert finals[1].start >= finals[0].end - 0.01  # both on the session's clock


def test_an_engine_whose_place_was_taken_is_let_go_so_its_model_can_leave_the_memory():
    started, out = time.monotonic(), queue.Queue()
    first = Speaking("第一句话")
    gone = weakref.ref(first)
    worker = StreamWorker(PC_AUDIO, playing(PC_AUDIO, started), first, out)
    del first
    worker.start(started)
    time.sleep(0.5)
    assert gone() is not None
    worker.change_engine(Speaking("last"))
    time.sleep(0.5)
    assert gone() is None
    worker.stop()


def test_until_the_new_model_is_loaded_nobody_hears_and_the_last_one_asked_for_wins():
    started, out, loading = time.monotonic(), queue.Queue(), Future()
    first, last = Speaking("第一句话"), Speaking("last")
    worker = StreamWorker(PC_AUDIO, playing(PC_AUDIO, started), first, out)
    worker.start(started)
    time.sleep(0.6)
    worker.change_engine(loading)
    time.sleep(0.4)
    heard = first.heard().size
    worker.change_engine(last)  # the user changed their mind while it loads
    time.sleep(0.7)
    worker.stop()
    assert first.heard().size == heard and last.samples
    assert [item.text for item in drain(out) if item.kind == FINAL] == ["第一句话", "last"]


class Long(RecordingEngine):
    """Wants longer pieces and some sound past the first one, as the model of many languages does."""

    pieces = Pieces(0.56, 0.11)
    PIECE, LEAD = 8960, 1760  # samples


@pytest.mark.parametrize("source, joined_at, silent", [
    (PC_AUDIO, 0.0, 0), (MICROPHONE, 0.0, 4480), (PC_AUDIO, 1.0, 7040), (MICROPHONE, 1.0, 2560)])
def test_pieces_end_on_the_session_s_clock_with_the_two_sources_half_a_piece_apart(source, joined_at, silent):
    """Two sources on one large model must not work at the same moment, whenever each one starts (PC test)."""
    kind = LOOPBACK if source == PC_AUDIO else INPUT
    stream = FakeStream(device(kind, 1), [np.full(4 * RATE, LEVEL, np.float32)])
    heard_at = RecognitionEvent(FINAL, "bonjour", source, silent / RATE, silent / RATE + 1, "", "fr")
    engine, out = Long([heard_at]), queue.Queue()
    opened_after = []  # seconds: a busy PC opens a device late

    def open_device():
        opened_after.append(time.monotonic() - began)
        return stream

    worker = StreamWorker(source, open_device, engine, out)
    began = time.monotonic()
    worker.start(began - joined_at, joined_at)
    deadline = began + 10
    while len(engine.samples) < 4 and time.monotonic() < deadline:
        time.sleep(0.02)
    worker.stop()
    sizes = [piece.size for piece in engine.samples]
    assert sizes[0] == Long.PIECE + Long.LEAD and set(sizes[1:-1]) == {Long.PIECE}
    first_sound = np.flatnonzero(engine.heard())[0]  # silence in front, up to its place on the clock
    assert silent <= first_sound <= silent + opened_after[0] * RATE + 1  # and for the moment the device took to open
    final = next(item for item in drain(out) if item.kind == FINAL)
    assert (final.start, final.end) == pytest.approx((joined_at, joined_at + 1))


def test_one_source_changes_its_engine_in_a_running_session_and_the_other_loses_nothing():
    ui, switches, loading = queue.Queue(), Switches(transcript=True), Future()
    session = Session([StreamPlan(PC_AUDIO, Devices(), lambda: ClockEngine(PC_AUDIO)),
                       StreamPlan(MICROPHONE, Devices(), lambda: ClockEngine(MICROPHONE))], ui, switches, echo_guard=None)
    began = time.monotonic()
    session.start()
    time.sleep(0.6)
    session.change_engine(MICROPHONE, loading)
    changed_at = time.monotonic() - began  # as it happened: a busy PC sleeps longer
    time.sleep(0.3)
    loading.set_result(ClockEngine(MICROPHONE))
    time.sleep(0.6)
    stopped_at = time.monotonic() - began
    session.stop()
    lines = [(line.final.source, round(line.final.end, 1)) for line in switches.opened[0]["transcript"].lines]
    assert [source for source, _ in lines] in ([MICROPHONE, PC_AUDIO, MICROPHONE], [MICROPHONE, MICROPHONE, PC_AUDIO])
    assert lines[0][1] == pytest.approx(changed_at, abs=0.3)  # the change closed the microphone's sentence, and only its
    assert all(end == pytest.approx(stopped_at, abs=0.3) for _, end in lines[1:])
    notices = [(item.source, item.kind) for item in drain(ui) if isinstance(item, StreamNotice)]
    assert (MICROPHONE, LOADING) in notices and (MICROPHONE, READY) in notices and (PC_AUDIO, LOADING) not in notices


def test_a_source_that_is_not_listening_has_no_engine_to_change():
    session = Session([StreamPlan(PC_AUDIO, Devices(), ClockEngine)], queue.Queue(), dict)
    session.start()
    session.change_engine(MICROPHONE, ClockEngine(MICROPHONE))
    session.stop()
    assert session.sources == [PC_AUDIO]
