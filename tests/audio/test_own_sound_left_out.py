"""Process loopback on this PC's own output (docs/read-aloud.md F5), with tones too quiet to disturb."""

import math
import subprocess
import sys
import time

import numpy as np
import pytest

from realtime_subtitles.audio.core_audio import audio_state, run_on_com_thread
from realtime_subtitles.audio.devices import LOOPBACK, AudioDevice
from realtime_subtitles.audio.own_sound_left_out import OwnSoundLeftOut, available
from realtime_subtitles.speech.player import WaveOut
from realtime_subtitles.speech.voices import Sound

RATE, OWN, OTHER = 48000, 1000, 440
LEVEL = 0.02
CHILD = ("from tests.audio.test_own_sound_left_out import tone, OTHER; import time\n"
         "from realtime_subtitles.speech.player import WaveOut\n"
         "sound = tone(OTHER, 3.0); player = WaveOut(sound); player.play(sound.samples); time.sleep(3.2)")


def tone(frequency: int, seconds: float) -> Sound:
    wave = LEVEL * 32767 * np.sin(2 * math.pi * frequency * np.arange(int(16000 * seconds)) / 16000)
    return Sound(wave.astype(np.int16).tobytes(), 16000, 1, 16)


def decibels(samples: np.ndarray, frequency: int) -> float:
    if samples.size < RATE // 100:
        return -math.inf  # Windows gives nothing for a moment while an idle output wakes up
    window = np.hanning(samples.size)
    turned = np.exp(-2j * np.pi * frequency * np.arange(samples.size) / RATE)
    return 20 * math.log10(2 * abs(np.sum(samples * window * turned)) / window.sum() + 1e-12)


def opened() -> OwnSoundLeftOut:
    if not available():
        pytest.skip("this Windows has no process loopback")
    made = OwnSoundLeftOut(AudioDevice("Output", LOOPBACK, 2, RATE, True, 0))
    deadline = time.monotonic() + 3
    while not made.ready and not made.failed and time.monotonic() < deadline:
        time.sleep(0.005)
    assert made.ready, made.failed
    return made


@pytest.fixture
def way():
    made = opened()
    yield made
    made.close()


def collect_from_now(way, seconds: float) -> np.ndarray:
    time.sleep(seconds)
    return way.read_ready()[::2]


def collect(way, seconds: float) -> np.ndarray:
    way.read_ready()
    return collect_from_now(way, seconds)


def test_it_hears_another_program_but_never_this_one_and_changes_no_device(way):
    before = run_on_com_thread(audio_state)
    if not any(before.defaults):
        pytest.skip("this PC has no output now")
    other = subprocess.Popen([sys.executable, "-c", CHILD])
    own = tone(OWN, 6.0)
    player = WaveOut(own)
    try:
        player.play(own.samples)
        heard, deadline = np.zeros(0), time.monotonic() + 5
        while time.monotonic() < deadline:
            heard = collect(way, 0.5)
            if decibels(heard, OTHER) > -50:
                heard = collect(way, 1.0)
                break
    finally:
        player.close()
        other.wait(10)
    assert decibels(heard, OTHER) == pytest.approx(20 * math.log10(LEVEL), abs=6) and decibels(heard, OWN) < -90
    assert run_on_com_thread(audio_state) == before


def test_once_ready_it_gives_sound_not_the_silence_it_warms_up_with(way):
    """Windows gives about 30 ms of silence first: used at once, that was a hole in the file (2026-12-29)."""
    if not any(run_on_com_thread(audio_state).defaults):
        pytest.skip("this PC has no output now")
    other = subprocess.Popen([sys.executable, "-c", CHILD])
    try:
        deadline = time.monotonic() + 5
        while decibels(collect(way, 0.2), OTHER) < -50:
            assert time.monotonic() < deadline, "the other program never played"
        for _ in range(5):
            fresh = opened()
            fresh.read_ready()  # as two_ways.py does: what came until now is let go
            first = collect_from_now(fresh, 0.15)
            fresh.close()
            assert first.size > 0.1 * RATE
            quiet = np.convolve(np.abs(first) < 1e-5, np.ones(48), "valid").max()  # samples of silence in any 1 ms
            assert quiet < 48
    finally:
        other.kill()
        other.wait(10)


def test_while_nothing_plays_it_still_keeps_time(way):
    assert collect(way, 1.0).size / RATE == pytest.approx(1.0, abs=0.1)


def test_a_format_windows_refuses_is_a_failure_not_a_crash():
    if not available():
        pytest.skip("this Windows has no process loopback")
    surround = OwnSoundLeftOut(AudioDevice("Output", LOOPBACK, 8, RATE, True, 0))
    surround._thread.join(5)
    assert surround.failed and not surround.ready and surround.read_ready().size == 0
    surround.close()
