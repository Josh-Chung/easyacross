"""Hold to talk (docs/hold-to-talk.md): with the microphone off, only what is said while the key is down gets past the
capture thread. The key and the sound are the test's own."""

import queue
import time

import numpy as np
import pytest

from realtime_subtitles.audio.convert import RECOGNIZER_RATE as RATE
from realtime_subtitles.audio.devices import INPUT, DeviceMissing
from realtime_subtitles.infra import log
from realtime_subtitles.infra.key_state import DEFAULT_KEY, KEYS
from realtime_subtitles.pipeline.hold_to_talk import HEARD, OPEN, TAIL_SECONDS, WAITING, HoldToTalk
from realtime_subtitles.pipeline.stream_worker import StreamNotice, StreamWorker
from realtime_subtitles.recognition.engine import MICROPHONE
from tests.pipeline.test_stream_worker import Opener, RecordingEngine, device

LEVEL = 0.5


class Key:
    """A key the test presses, with every question asked about one."""

    def __init__(self):
        self.down, self.asked = set(), []

    def __call__(self, code):
        self.asked.append(code)
        return code in self.down

    def press(self, name="right_ctrl"):
        self.down.add(KEYS[name])

    def let_go(self):
        self.down.clear()


class Voice:
    """A microphone that always hears a loud voice, a piece each time it is read."""

    def __init__(self):
        self.device, self.closed, self._given, self._began = device(INPUT), False, 0, time.monotonic()

    def read_ready(self):
        due = round((time.monotonic() - self._began) * self.device.sample_rate)
        count, self._given = due - self._given, due
        return np.full(count * self.device.channels, LEVEL, np.float32)

    def close(self):
        self.closed = True


class Tap:
    def __init__(self):
        self.pieces = []

    def add(self, source, position, samples):
        self.pieces.append((position, samples.copy()))

    def heard(self):
        end = max(position + samples.size for position, samples in self.pieces)
        whole = np.zeros(end, np.float32)
        for position, samples in self.pieces:
            whole[position:position + samples.size] = samples
        return whole


@pytest.fixture
def key():
    return Key()


@pytest.fixture
def now(monkeypatch):
    clock = [100.0]
    return clock


def talking(key, on=False, name=DEFAULT_KEY, clock=time.monotonic):
    talk = HoldToTalk(key, clock)
    talk.set(on, name)
    return talk


# --- the key ----------------------------------------------------------------------------


def test_off_it_is_heard_while_the_key_is_down_and_a_little_longer(key, now):
    talk = talking(key, clock=lambda: now[0])
    assert talk.state() == WAITING
    key.press()
    assert talk.state() == HEARD
    now[0] += 20
    assert talk.state() == HEARD
    key.let_go()
    now[0] += TAIL_SECONDS - 0.01
    assert talk.state() == HEARD
    now[0] += 0.02
    assert talk.state() == WAITING
    assert TAIL_SECONDS == 0.3


def test_on_it_is_always_heard_and_no_key_is_asked_about(key):
    talk = talking(key, on=True)
    key.press()
    assert talk.state() == OPEN and key.asked == []


def test_only_the_chosen_key_is_asked_about_and_others_may_be_down(key):
    talk = talking(key, name="f9")
    key.press(), key.down.add(0x20)  # Right Ctrl, and Space for a meeting app
    assert talk.state() == WAITING
    key.press("f9")
    assert talk.state() == HEARD and set(key.asked) == {KEYS["f9"]}


@pytest.mark.parametrize("name", ["", "space", None, 7, ["f8"]])
def test_an_unknown_key_counts_as_right_ctrl(key, name):
    talk = talking(key, name=name)
    key.press("right_ctrl")
    assert talk.state() == HEARD and DEFAULT_KEY == "right_ctrl"


def test_switched_with_the_key_down_it_follows_at_once(key):
    talk = talking(key, on=True)
    key.press()
    talk.set(False, DEFAULT_KEY)
    assert talk.state() == HEARD
    talk.set(True, DEFAULT_KEY)
    assert talk.state() == OPEN


# --- the sound --------------------------------------------------------------------------


@pytest.fixture
def listening(key):
    """A microphone that hears a voice all the time, off and ready."""
    engine, out, tap, stream = RecordingEngine(), queue.Queue(), Tap(), Voice()
    worker = StreamWorker(MICROPHONE, Opener(stream), engine, out, tap=tap, talk=talking(key))
    worker.engine, worker.out, worker.tap, worker.stream = engine, out, tap, stream
    worker.start(time.monotonic())
    yield worker
    worker.stop()


def test_with_the_key_up_nothing_of_it_reaches_the_recognizer_or_the_file(listening):
    time.sleep(0.6)
    listening.stop()
    heard, saved = listening.engine.heard(), listening.tap.heard()
    assert np.abs(heard).max() == 0 and np.abs(saved).max() == 0
    assert heard.size > RATE * 0.4 and saved.size > RATE * 0.4  # silence as long as the sound
    assert listening.stream.closed


def test_from_the_press_to_after_the_release_all_of_it_gets_through(listening, key):
    time.sleep(0.4)
    key.press()
    pressed = time.monotonic() - listening._session_start
    time.sleep(0.5)
    key.let_go()
    let_go = time.monotonic() - listening._session_start
    time.sleep(0.7)
    listening.stop()
    saved, heard = listening.tap.heard(), listening.engine.heard()
    for sound in (saved, heard[heard.size - saved.size:]):  # the recognizer's begins with half a piece of silence
        loud = np.flatnonzero(np.abs(sound) > LEVEL / 2) / RATE
        assert loud[0] <= pressed + 0.03 and loud[0] >= pressed - 0.1  # a busy PC may read a little late
        assert let_go + TAIL_SECONDS - 0.03 <= loud[-1] <= let_go + TAIL_SECONDS + 0.1
        assert np.count_nonzero(np.abs(sound) > LEVEL / 2) / RATE == pytest.approx(loud[-1] - loud[0], abs=0.02)  # no hole


def notices(out):
    told = []
    while not out.empty():
        item = out.get()
        if isinstance(item, StreamNotice) and item.kind in (OPEN, WAITING, HEARD):
            told.append((item.kind, item.message))
    return told


def test_the_window_is_told_each_change_in_words_and_the_log_never(listening, key, tmp_path):
    path = log.start_log_file(tmp_path)
    try:
        time.sleep(0.1)
        key.press()
        time.sleep(0.1)
        key.let_go()
        time.sleep(TAIL_SECONDS + 0.1)
        listening._talk.set(False, "f8")
        time.sleep(0.1)
        listening._talk.set(True, "f8")
        time.sleep(0.1)
    finally:
        log.stop_log_file()
    assert notices(listening.out) == [
        (WAITING, "Mic off: hold Right Ctrl to talk"), (HEARD, "Hearing you"), (WAITING, "Mic off: hold Right Ctrl to talk"),
        (WAITING, "Mic off: hold F8 to talk"), (OPEN, "")]
    written = path.read_text(encoding="utf-8").lower()
    assert not any(word in written for word in ("waiting", "heard", "hold", "ctrl", "f8", "talk"))


def test_the_window_is_told_while_the_device_is_missing_too(key):
    out = queue.Queue()
    worker = StreamWorker(MICROPHONE, Opener(DeviceMissing("gone")), RecordingEngine(), out, talk=talking(key))
    worker.start(time.monotonic())
    time.sleep(0.2)
    worker.stop()
    assert notices(out) == [(WAITING, "Mic off: hold Right Ctrl to talk")]


def test_a_stopped_stream_asks_about_no_key(listening, key):
    time.sleep(0.1)
    listening.stop()
    key.asked.clear()
    time.sleep(0.1)
    assert key.asked == []
