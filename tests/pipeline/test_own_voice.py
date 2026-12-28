"""A session never hears the app's own voice (docs/read-aloud.md, F5 and F6)."""

import queue
import time

import numpy as np
import pytest

from realtime_subtitles.app import live as live_module
from realtime_subtitles.audio.devices import INPUT, LOOPBACK, AudioDevice, DeviceMissing
from realtime_subtitles.audio.host import DevicesChanged
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.pipeline.own_voice import ECHO_SECONDS, OwnVoice
from realtime_subtitles.pipeline.session import Session, StreamPlan
from realtime_subtitles.pipeline.stream_worker import DISCONNECTED, LISTENING, SILENCED, StreamNotice, StreamWorker
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui.subtitle_model import SubtitleModel

RATE = 16000
PACKET = RATE // 100
LEVEL = 0.5
KINDS = {PC_AUDIO: LOOPBACK, MICROPHONE: INPUT}


class ScriptedStream:
    """A device that always plays. Before packet n is handed over, steps[n]() runs: what happens during that read."""

    def __init__(self, source: str, steps: dict, packets: int):
        self.device = AudioDevice("Test device", KINDS[source], 1, RATE, True, 0)
        self._steps, self._packets, self.given = steps, packets, 0

    def read_ready(self) -> np.ndarray:
        if self.given >= self._packets:
            return np.zeros(0, np.float32)
        step = self._steps.get(self.given)
        self.given += 1
        if step is not None:
            step()
        return np.full(PACKET, LEVEL, np.float32)

    def close(self) -> None:
        pass


class DeafEngine:
    def __init__(self):
        self.samples = []

    def accept(self, samples):
        self.samples.append(samples.copy())
        return []

    def finish(self):
        return []


class Tap:
    def __init__(self):
        self.pieces = []

    def add(self, source, position, samples):
        self.pieces.append((position, samples.copy()))


def heard_packets(tap: Tap, count: int) -> list[bool]:
    """For each packet of the session: whether any of its sound was handed on. Every piece must be in its place."""
    sound, expected = [], 0
    for position, samples in tap.pieces:
        assert position == expected, "the files' time is off"
        expected += samples.size
        sound.append(samples)
    whole = np.concatenate(sound)[:count * PACKET]
    return [bool(np.abs(packet).max() > 0.01) for packet in whole.reshape(count, PACKET)]


def run_script(source: str, voice: OwnVoice, steps: dict, packets: int = 12) -> tuple[Tap, DeafEngine, list]:
    tap, engine, out = Tap(), DeafEngine(), queue.Queue()
    stream = ScriptedStream(source, steps, packets)
    worker = StreamWorker(source, lambda: stream, engine, out, tap=tap, own_voice=voice)
    worker.start(time.monotonic())
    deadline = time.monotonic() + 10.0
    while stream.given < packets and time.monotonic() < deadline:
        time.sleep(0.005)
    worker.stop()
    assert stream.given == packets
    return tap, engine, [item.kind for item in out.queue if isinstance(item, StreamNotice)]


@pytest.fixture
def no_echo(monkeypatch):
    """No wait for the echo, so a script says exactly which read is which."""
    monkeypatch.setitem(ECHO_SECONDS, PC_AUDIO, 0.0)
    monkeypatch.setitem(ECHO_SECONDS, MICROPHONE, 0.0)


@pytest.mark.parametrize("source", [PC_AUDIO, MICROPHONE])
def test_what_is_read_while_the_voice_speaks_is_silence_and_every_other_sound_keeps_its_place(no_echo, source):
    voice = OwnVoice()
    tap, engine, kinds = run_script(source, voice, {4: voice.speaks, 8: voice.ended})
    # Read 4: the voice began while it was read, so it may hold it. Read 8: it ended, and what the device had stored
    # may still hold it. From read 9 on the sound is the PC's or the user's again.
    assert heard_packets(tap, 12) == [True] * 4 + [False] * 5 + [True] * 3
    recognized = np.concatenate(engine.samples)
    assert np.count_nonzero(np.abs(recognized) > 0.01) == 7 * PACKET  # the recognizer hears no more than the file
    assert kinds == [LISTENING, SILENCED, LISTENING]


@pytest.mark.parametrize("source", [PC_AUDIO, MICROPHONE])
def test_the_echo_after_the_voice_is_silence_too(source):
    voice = OwnVoice()
    ended_at = []

    def end():
        voice.ended()
        ended_at.append(time.monotonic())

    assert not voice.may_be_heard(source)
    voice.speaks()
    assert voice.may_be_heard(source)
    end()
    assert voice.may_be_heard(source)
    while voice.may_be_heard(source):
        time.sleep(0.005)
    assert time.monotonic() - ended_at[0] == pytest.approx(ECHO_SECONDS[source], abs=0.1)


def test_a_session_started_while_the_voice_speaks_does_not_hear_it():
    voice = OwnVoice()
    voice.speaks()
    tap, _, kinds = run_script(PC_AUDIO, voice, {})
    assert heard_packets(tap, 12) == [False] * 12
    assert kinds == [LISTENING, SILENCED]


def test_a_device_opened_again_while_the_voice_speaks_does_not_let_it_in(no_echo):
    voice, tap, out = OwnVoice(), Tap(), queue.Queue()

    def changed():
        voice.speaks()
        raise DevicesChanged("changed")

    streams = [ScriptedStream(PC_AUDIO, {2: changed}, 12), ScriptedStream(PC_AUDIO, {}, 6)]
    last = streams[1]
    worker = StreamWorker(PC_AUDIO, lambda: streams.pop(0), DeafEngine(), out, tap=tap, own_voice=voice)
    worker.start(time.monotonic())
    deadline = time.monotonic() + 10.0
    while last.given < 6 and time.monotonic() < deadline:
        time.sleep(0.005)
    worker.stop()
    sound = np.concatenate([samples for _, samples in tap.pieces])
    assert last.given == 6 and np.count_nonzero(sound) == 2 * PACKET  # only what came before the voice


def test_a_missing_device_stays_disconnected_while_the_voice_speaks():
    voice, out = OwnVoice(), queue.Queue()
    voice.speaks()

    def missing():
        raise DeviceMissing("Test device")

    worker = StreamWorker(MICROPHONE, missing, DeafEngine(), out, own_voice=voice)
    worker.start(time.monotonic())
    time.sleep(0.2)
    worker.stop()
    assert [item.kind for item in out.queue] == [DISCONNECTED]


def test_the_window_marks_a_silenced_source_in_words_until_it_listens_again(no_echo):
    voice, model, out = OwnVoice(), SubtitleModel(), queue.Queue()
    stream = ScriptedStream(MICROPHONE, {2: voice.speaks, 5: voice.ended}, 8)
    worker = StreamWorker(MICROPHONE, lambda: stream, DeafEngine(), out, own_voice=voice)
    worker.start(time.monotonic())
    time.sleep(0.4)
    worker.stop()
    labels = []
    while not out.empty():
        model.handle(out.get())
        labels.append([mark.label for mark in model.marks()])
    assert labels == [[], ["Microphone paused while reading aloud"], []]


def test_every_source_of_a_session_knows_the_voice_also_one_switched_on_later():
    voice, uses = OwnVoice(), []

    class Watched(OwnVoice):
        def may_be_heard(self, source):
            uses.append(source)
            return voice.may_be_heard(source)

    def plan(source):
        return StreamPlan(source, lambda: ScriptedStream(source, {}, 1000), DeafEngine)

    session = Session([plan(PC_AUDIO)], queue.Queue(), dict, own_voice=Watched())
    session.start()
    time.sleep(0.1)
    session.start_source(plan(MICROPHONE))
    time.sleep(0.1)
    session.stop()
    assert set(uses) == {PC_AUDIO, MICROPHONE}


def test_a_live_session_hands_the_app_s_voice_to_its_session(monkeypatch):
    given = {}

    class FakeSession:
        def __init__(self, *args, **options):
            given.update(options)

    class FakeHost:
        def opener(self, kind, name=""):
            return lambda: None

    monkeypatch.setattr(live_module, "Session", FakeSession)
    monkeypatch.setattr(live_module, "AudioHost", FakeHost)
    voice = OwnVoice()
    live_module.LiveSession(load_defaults(), lambda *heard: None, queue.Queue(), own_voice=voice)
    assert given["own_voice"] is voice
