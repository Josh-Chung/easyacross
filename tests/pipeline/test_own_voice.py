"""A session never hears the app's own voice (docs/read-aloud.md, F5 and F6)."""

import queue
import time

import numpy as np
import pytest

from realtime_subtitles.app import live as live_module
from realtime_subtitles.audio.devices import INPUT, LOOPBACK, AudioDevice, DeviceMissing
from realtime_subtitles.audio.host import DevicesChanged
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.pipeline import stream_worker
from realtime_subtitles.pipeline.own_voice import ECHO_SECONDS, OwnVoice
from realtime_subtitles.pipeline.session import Session, StreamPlan
from realtime_subtitles.pipeline.stream_worker import DISCONNECTED, LISTENING, SILENCED, StreamNotice, StreamWorker
from realtime_subtitles.pipeline.two_ways import TwoWays, on_the_clock, settled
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
    """What a source hands on once its device is open. On a busy PC its thread begins late, and it hands on silence for
    that time first, so the files keep their time: that part is no part of a script (seen 2026-12-29)."""

    def __init__(self):
        self.pieces = []

    def opens(self, stream):
        self.pieces.clear()
        return stream

    def add(self, source, position, samples):
        self.pieces.append((position, samples.copy()))


def heard_packets(tap: Tap, count: int) -> list[bool]:
    """For each packet of the session: whether any of its sound was handed on. Every piece must be in its place."""
    sound, expected = [], tap.pieces[0][0]
    for position, samples in tap.pieces:
        assert position == expected, "the files' time is off"
        expected += samples.size
        sound.append(samples)
    whole = np.concatenate(sound)[:count * PACKET]
    return [bool(np.abs(packet).max() > 0.01) for packet in whole.reshape(count, PACKET)]


def run_script(source: str, voice: OwnVoice, steps: dict, packets: int = 12) -> tuple[Tap, DeafEngine, list]:
    tap, engine, out = Tap(), DeafEngine(), queue.Queue()
    stream = ScriptedStream(source, steps, packets)
    worker = StreamWorker(source, lambda: tap.opens(stream), engine, out, tap=tap, own_voice=voice)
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


@pytest.fixture
def no_clock(monkeypatch):
    """A script plays faster than the clock, so the clock's correction, which has its own tests, stays out of it."""
    monkeypatch.setattr(stream_worker, "on_the_clock", lambda samples, written, elapsed: samples)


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


# The better way (F5): PC audio goes on while the voice reads, heard through a way that leaves it out

OTHERS = 0.25  # the level of what other programs play, as the other way gives it


class FakeOtherWay:
    """Gives a packet a read once ready; the test says when that is."""

    def __init__(self, ready=True, failed=""):
        self.ready, self.failed, self.closed, self.reads = ready, failed, False, 0

    def read_ready(self):
        self.reads += 1
        return np.full(PACKET, OTHERS, np.float32) if self.ready else np.zeros(0, np.float32)

    def close(self):
        self.closed = True


def levels(tap: Tap) -> list[float]:
    """The level of each run of sound handed on, in order: silence 0, ordinary LEVEL, the other way OTHERS."""
    whole, found = np.concatenate([samples for _, samples in tap.pieces]), []
    for level in np.round(whole[PACKET // 2::PACKET], 2).tolist():
        if not found or found[-1] != level:
            found.append(level)
    return found


def two_ways(voice, steps, others, packets=20) -> tuple[Tap, list, list]:
    """PC audio through a script, with these other ways to be opened in turn."""
    opened, tap, out = [], Tap(), queue.Queue()

    def open_other(device):
        opened.append(others.pop(0))
        return opened[-1]

    script = ScriptedStream(PC_AUDIO, steps, packets)
    stream = TwoWays(script, voice, open_other)
    worker = StreamWorker(PC_AUDIO, lambda: tap.opens(stream), DeafEngine(), out, tap=tap, own_voice=voice)
    worker.start(time.monotonic())
    deadline = time.monotonic() + 10.0
    while script.given < packets and time.monotonic() < deadline:
        time.sleep(0.005)
    worker.stop()
    return tap, opened, [item.kind for item in out.queue if isinstance(item, StreamNotice)]


def test_pc_audio_goes_on_without_the_voice_and_shows_no_mark(no_echo, no_clock):
    voice = OwnVoice()
    tap, [other], kinds = two_ways(voice, {4: voice.coming, 8: voice.speaks, 14: voice.ended}, [FakeOtherWay()])
    assert levels(tap) == [LEVEL, OTHERS, LEVEL] and other.closed
    assert kinds == [LISTENING]


def test_the_other_way_not_ready_yet_is_silence_never_the_voice(no_echo, no_clock):
    voice, late = OwnVoice(), FakeOtherWay(ready=False)

    def ready():
        late.ready = True

    tap, _, kinds = two_ways(voice, {4: voice.coming, 6: voice.speaks, 10: ready, 16: voice.ended}, [late])
    assert levels(tap) == [LEVEL, 0.0, OTHERS, LEVEL]
    assert kinds == [LISTENING, SILENCED, LISTENING]


def test_a_way_that_fails_midway_is_silence_until_the_voice_ends_and_is_tried_again_next_time(no_echo, no_clock):
    voice, broken, good = OwnVoice(), FakeOtherWay(), FakeOtherWay()

    def fail():
        broken.ready, broken.failed = False, "COMError"

    def again():
        voice.coming()
        voice.speaks()

    tap, opened, _ = two_ways(voice, {2: again, 8: fail, 14: voice.ended, 20: again, 26: voice.ended},
                              [broken, good], packets=32)
    # The voice speaks at once here, so each reading begins with a moment of silence; the first one ends in silence too
    assert levels(tap) == [LEVEL, 0.0, OTHERS, 0.0, LEVEL, 0.0, OTHERS, LEVEL]
    assert opened == [broken, good] and broken.closed and good.closed


def test_a_device_lost_while_the_voice_speaks_lets_go_of_both_ways():
    voice, other = OwnVoice(), FakeOtherWay()
    voice.coming()
    stream = TwoWays(ScriptedStream(PC_AUDIO, {}, 10), voice, lambda device: other)
    stream.read_ready()
    stream.close()
    assert other.closed


def test_after_a_reading_the_stream_has_exactly_the_sound_the_ordinary_way_gave():
    """However the two ways' packets fell, nothing adds up over many readings (the real check, 2026-12-29: with only
    the clock to go by, up to 53 ms off after 20 readings, and 30 ms of silence cut in)."""
    voice = OwnVoice()

    class Uneven(FakeOtherWay):
        def read_ready(self):
            return super().read_ready()[:PACKET - 7]  # each read a little short

    stream = TwoWays(ScriptedStream(PC_AUDIO, {}, 1000), voice, lambda device: Uneven())
    given, moved = 0, []
    for number in range(60):
        {5: voice.coming, 8: voice.speaks, 40: voice.ended}.get(number, lambda: None)()
        if number == 45:
            time.sleep(ECHO_SECONDS[PC_AUDIO] + 0.05)  # the clock is coarse
        given += stream.read_ready().size
        if stream.owed is not None:
            given += stream.owed
            moved.append(stream.owed)
    assert given == 60 * PACKET and len(moved) == 2 and moved[0] == 0 and moved[1] > 0


@pytest.mark.parametrize(("owed", "size", "in_front"), [(0, 160, 0), (40, 200, 40), (-40, 120, 0), (-500, 0, 0)])
def test_what_a_stream_owes_is_put_in_front_or_left_out(owed, size, in_front):
    moved = settled(np.ones(160, np.float32), owed)
    assert moved.size == size and not moved[:in_front].any() and moved[in_front:].all()


def test_each_change_of_way_keeps_the_stream_near_the_session_s_clock():
    second = RATE
    on_time = np.ones(PACKET, np.float32)
    assert on_the_clock(on_time, 1 * second, 1.0 + 0.02) is on_time  # within the tolerance: no click is cut in
    late = on_the_clock(on_time, 1 * second, 1.0 + 0.11)
    assert late.size == PACKET + round(0.08 * RATE) and not late[:late.size - PACKET].any()
    early = on_the_clock(np.ones(10 * PACKET, np.float32), 1 * second, 1.0 + 0.04)
    assert early.size == 2 * PACKET  # what would come too early is left out


def test_a_reading_that_never_spoke_leaves_no_echo_to_wait_for():
    voice = OwnVoice()
    voice.coming()
    assert voice.near(PC_AUDIO) and not voice.may_be_heard(PC_AUDIO)
    voice.ended()
    assert not voice.near(PC_AUDIO) and not voice.may_be_heard(MICROPHONE)


def test_only_pc_audio_is_opened_with_two_ways_and_only_where_windows_has_the_other(monkeypatch):
    class Host:
        def opener(self, kind, name=""):
            return lambda: ScriptedStream(PC_AUDIO if kind == LOOPBACK else MICROPHONE, {}, 1)

    settings, voice = load_defaults(), OwnVoice()
    for there in (True, False):
        monkeypatch.setattr(live_module, "available", lambda: there)
        pc, mic = (live_module.plan_for(source, settings, Host(), lambda *heard: DeafEngine(), voice).open_device()
                   for source in (PC_AUDIO, MICROPHONE))
        assert isinstance(pc, TwoWays) is there and isinstance(mic, ScriptedStream)
