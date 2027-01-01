"""The audio file's own copy in full quality, beside the recognizer's (docs/audio-quality.md)."""

import queue

import numpy as np
import pytest

from realtime_subtitles.audio.convert import INPUT_1, INPUT_2
from realtime_subtitles.audio.devices import INPUT, LOOPBACK, AudioDevice
from realtime_subtitles.output.audio_file import QUALITIES
from realtime_subtitles.pipeline.full_copy import FullCopy, full_copy
from realtime_subtitles.pipeline.hold_to_talk import HoldToTalk
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.pipeline.stream_worker import StreamWorker
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from tests.pipeline.test_stream_worker import FakeStream, Opener, RecordingEngine, run

FULL = 48000


class Tap:
    """An audio file that keeps what it is given, at its place."""

    def __init__(self, rate=FULL):
        self.rate, self.given = rate, []

    def add(self, source, position, samples):
        self.given.append((position, samples))

    def whole(self, channels=2):
        end = max(at + len(samples) for at, samples in self.given)
        out = np.zeros((end, channels), np.float32)
        for at, samples in self.given:
            out[at:at + len(samples)] = samples if samples.ndim == 2 else samples[:, None]
        return out


def tone(hertz, seconds=0.5, rate=FULL, level=0.5):
    return (level * np.sin(2 * np.pi * hertz * np.arange(round(seconds * rate)) / rate)).astype(np.float32)


def pieces(frames, channels, rate, seconds=0.01):
    step = round(seconds * rate) * channels
    return [frames[at:at + step] for at in range(0, frames.size, step)]


def stream(kind, channels, frames, rate=FULL):
    return FakeStream(AudioDevice("Test", kind, channels, rate, True, 0), pieces(frames, channels, rate))


def heard(tap, source, device, **more):
    engine = RecordingEngine()
    run(StreamWorker(source, Opener(device), engine, queue.Queue(), tap=tap, **more), 0.4)
    return engine.heard()


def strength(samples, hertz, rate=FULL):
    return 2 * abs(np.mean(samples * np.exp(-2j * np.pi * hertz * np.arange(samples.size) / rate)))


def test_a_file_in_speech_quality_takes_the_recognizer_s_copy():
    assert full_copy(None, PC_AUDIO) is None and full_copy(Tap(QUALITIES["speech"].rate), PC_AUDIO) is None
    assert full_copy(Tap(QUALITIES["films"].rate), PC_AUDIO) and full_copy(Tap(QUALITIES["music"].rate), PC_AUDIO)


@pytest.mark.parametrize("rate", [44100, 48000, 96000])
def test_left_and_right_keep_their_own_high_tones_at_any_rate(rate):
    frames = np.column_stack([tone(12000, rate=rate), tone(9000, rate=rate)]).ravel()
    tap = Tap()
    heard(tap, PC_AUDIO, stream(LOOPBACK, 2, frames, rate))
    sound = tap.whole()
    at = int(np.argmax(np.abs(sound).max(axis=1) > 0.2))
    left, right = sound[at + 2400:at + 16800].T  # a whole number of waves of both
    assert strength(left, 12000) == pytest.approx(0.5, abs=0.02) and strength(right, 9000) == pytest.approx(0.5, abs=0.02)
    assert strength(left, 9000) < 0.005 and strength(right, 12000) < 0.005


@pytest.mark.parametrize("channels", [1, 2, 6])
def test_the_recognizer_hears_the_same_samples_in_every_quality(channels):
    frames = np.random.default_rng(1).normal(0, 0.1, FULL // 2 * channels).astype(np.float32)
    sounds = [heard(tap, PC_AUDIO, stream(LOOPBACK, channels, frames)) for tap in (None, Tap(16000), Tap())]
    begins = [int(np.argmax(sound != 0)) for sound in sounds]
    length = 7000
    assert all(np.array_equal(sound[at:at + length], sounds[0][begins[0]:begins[0] + length])
               for sound, at in zip(sounds, begins))


@pytest.mark.parametrize("choice, hertz", [(INPUT_1, 1000), (INPUT_2, 3000)])
def test_the_microphone_is_its_chosen_input_alone_for_both_sides(choice, hertz):
    frames, tap = np.column_stack([tone(1000), tone(3000)]).ravel(), Tap()
    heard(tap, MICROPHONE, stream(INPUT, 2, frames), input_channel=choice)
    assert all(samples.ndim == 1 for _at, samples in tap.given)  # mono: the mixer puts it on both sides
    sound = tap.whole(1)[:, 0]
    at = int(np.argmax(np.abs(sound) > 0.05))
    assert strength(sound[at:at + 14400], hertz) > 0.4 and strength(sound[at:at + 14400], 4000 - hertz) < 0.01


@pytest.mark.parametrize("channels, lit, expected", [
    (6, 0, (1, 0)), (6, 1, (0, 1)), (6, 2, (.707, .707)), (6, 3, (0, 0)), (6, 4, (.707, 0)), (6, 5, (0, .707)),
    (8, 4, (.707, 0)), (8, 5, (0, .707)), (8, 6, (.707, 0)), (8, 7, (0, .707)), (4, 1, (0, 1)), (4, 2, (0, 0))])
def test_surround_sound_folds_into_left_and_right(channels, lit, expected):
    frames = np.zeros((480, channels), np.float32)
    frames[:, lit] = 0.5
    tap = Tap()
    copy = FullCopy(tap, PC_AUDIO)
    copy.opened(FULL)
    copy.sound(frames.ravel(), channels, "all", moved=0)
    assert np.allclose(tap.whole()[100], np.array(expected) * 0.5, atol=0.001)


def test_the_app_s_own_voice_is_in_no_full_copy():
    voice = OwnVoice()
    voice.speaks()
    tap = Tap()
    heard(tap, PC_AUDIO, stream(LOOPBACK, 2, np.repeat(tone(1000), 2)), own_voice=voice)
    assert tap.given and not tap.whole().any()


@pytest.mark.parametrize("down", [False, True])
def test_a_microphone_waiting_for_its_key_is_in_no_full_copy(down):
    talk = HoldToTalk(lambda code: down)
    talk.set(on=False, key="right_ctrl")
    tap = Tap()
    heard(tap, MICROPHONE, stream(INPUT, 1, tone(1000)), talk=talk)
    assert tap.given and tap.whole().any() == down


def test_silence_ends_both_copies_at_one_place_so_they_never_drift():
    tap = Tap()
    copy = FullCopy(tap, PC_AUDIO)
    written = 0  # the recognizer's, which gains three samples and loses two at every turn, as a converter's ends do
    for turn in range(3600):
        copy.opened(FULL)
        copy.sound(np.full(960, 0.1, np.float32), 2, "all", moved=0)
        written += 163
        copy.silence_until(written + 50)
        written += 50
        assert tap.given[-1][0] == turn * 213 * 3
        tap.given.clear() if turn < 3599 else None


@pytest.mark.parametrize("moved", [0, 40, -40, -1000])
def test_a_copy_moved_on_the_clock_moves_the_file_s_as_far(moved):
    tap = Tap()
    copy = FullCopy(tap, PC_AUDIO)
    copy.opened(FULL)
    ramp = np.repeat(np.arange(480, dtype=np.float32) / 480, 2)
    copy.sound(ramp, 2, "all", moved=moved)
    place, sound = tap.given[0]
    assert place == max(0, moved) * 3 and len(sound) == max(0, 480 - max(0, -moved) * 3)
    assert not len(sound) or sound[0, 0] == pytest.approx(max(0, -moved) * 3 / 480)
