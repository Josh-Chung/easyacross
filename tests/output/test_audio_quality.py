"""The audio file in full quality (docs/audio-quality.md): what test_audio_file.py asks of Speech, for Films and Music."""

import json
import subprocess
import sys
from datetime import datetime

import numpy as np
import pytest

from realtime_subtitles.output import audio_file
from realtime_subtitles.output.audio_file import (CEILING, FULL_SCALE, LAG_SECONDS, MIN_FREE_BYTES, QUALITIES, AudioFile, Limiter,
                                                  Mixer)
from realtime_subtitles.output.save_folder import SAVING_MOVED, SAVING_STOPPED
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from tests.output.test_audio_file import KILLED_RECORDER, WALL_START, Clock, EncoderTap, LosableFile, needs_ffmpeg

RATE = 48000
NAME = "2026-12-08_14-03.mp3"
full = pytest.mark.parametrize("quality", ["films", "music"])
every = pytest.mark.parametrize("quality", list(QUALITIES))


def tone(hertz, seconds=0.5, level=0.5, rate=RATE):
    return (level * np.sin(2 * np.pi * hertz * np.arange(round(seconds * rate)) / rate)).astype(np.float32)


def sides(left, right):
    return np.column_stack([left, right]).astype(np.float32)


def open_file(folder, quality, clock, notices=None, default=None, free=lambda folder: 10 * MIN_FREE_BYTES, now=lambda: WALL_START):
    audio = AudioFile(folder, default or folder / "default", WALL_START, notify=(notices if notices is not None else []).append,
                      now=now, clock=clock, free_bytes=free, quality=quality)
    audio.start(clock.now, background=False)
    return audio


def feed(audio, clock, **sources):
    """Each source's sound in half-second steps, as the app's threads hand it over."""
    step, begins = audio.rate // 2, round((clock.now - audio.session_start) * audio.rate)
    for at in range(0, max(len(sound) for sound in sources.values()), step):
        for source, sound in sources.items():
            audio.add(source, begins + at, sound[at:at + step])
        clock.now += 0.5
        audio.write_ready()


def decode(path, channels=2, rate=RATE):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, channels)


def strength(samples, hertz, rate=RATE):
    return 2 * abs(np.mean(samples * np.exp(-2j * np.pi * hertz * np.arange(samples.size) / rate)))


@needs_ffmpeg
@pytest.mark.parametrize("quality, rate, channels, kbps, megabytes", [
    ("speech", 16000, 1, 32, 15), ("films", 48000, 2, 128, 58), ("music", 48000, 2, 192, 86), ("unheard of", 16000, 1, 32, 15)])
def test_each_file_has_its_promised_sound_and_size(tmp_path, quality, rate, channels, kbps, megabytes):
    clock = Clock()
    audio = open_file(tmp_path, quality, clock)
    feed(audio, clock, **{PC_AUDIO: np.random.default_rng(1).normal(0, 0.1, 20 * rate).astype(np.float32)})
    audio.close()
    found = json.loads(subprocess.run(["ffprobe", "-v", "error", "-of", "json", "-show_entries", "stream=sample_rate,channels,bit_rate",
                                       str(tmp_path / NAME)], capture_output=True, text=True, check=True).stdout)["streams"][0]
    assert (found["sample_rate"], found["channels"], found["bit_rate"]) == (str(rate), channels, str(kbps * 1000))
    an_hour = (tmp_path / NAME).stat().st_size * 180 / 1e6
    assert an_hour == pytest.approx(kbps * 0.45, rel=0.02) and abs(an_hour - megabytes) < 1  # what the setting says


@needs_ffmpeg
@full
def test_high_tones_keep_their_side_and_the_microphone_is_in_the_middle(tmp_path, quality):
    clock = Clock()
    audio = open_file(tmp_path, quality, clock)
    feed(audio, clock, **{PC_AUDIO: sides(tone(12000, 3, 0.3), tone(9000, 3, 0.3)), MICROPHONE: tone(1000, 3, 0.2)})
    audio.close()
    left, right = decode(tmp_path / NAME)[RATE:2 * RATE].T
    assert strength(left, 12000) == pytest.approx(0.3, rel=0.1) and strength(right, 9000) == pytest.approx(0.3, rel=0.1)
    assert strength(right, 12000) < 0.01 and strength(left, 9000) < 0.01
    assert strength(left, 1000) == pytest.approx(0.2, rel=0.1) and strength(right, 1000) == pytest.approx(strength(left, 1000), rel=0.03)


@needs_ffmpeg
@full
def test_a_tone_is_found_within_50_ms_of_its_time_also_handed_over_late(tmp_path, quality):
    clock = Clock()
    audio = open_file(tmp_path, quality, clock)
    clock.now += 2.0
    audio.write_ready()
    audio.add(MICROPHONE, RATE, tone(1000, 0.05))  # said at 1.0 s, delivered at 2.0 s
    audio.add(PC_AUDIO, 3 * RATE, sides(tone(12000, 0.05), np.zeros(2400)))
    clock.now += 4.0
    audio.close()
    heard = np.abs(decode(tmp_path / NAME))
    assert abs(int(np.argmax(heard[:, 1] > 0.1)) - RATE) <= 0.05 * RATE
    assert abs(int(np.argmax(heard[2 * RATE:, 0] > 0.1)) + 2 * RATE - 3 * RATE) <= 0.05 * RATE
    assert abs(len(heard) / RATE - 6.0) < 0.2


@full
def test_left_and_right_are_turned_down_together_and_never_pass_the_ceiling(quality):
    limiter = Limiter(QUALITIES[quality])
    sound = sides(tone(1000, 1, 1.6), tone(3000, 1, 0.2))
    out = np.concatenate([limiter.process(sound[at:at + RATE // 2]) for at in (0, RATE // 2)] + [limiter.flush()])[limiter.behind:]
    assert np.abs(out).max() <= CEILING + 1e-6
    loud = np.abs(sound[:, 0]) > 0.1
    both = loud & (np.abs(sound[:, 1]) > 0.01)
    assert np.allclose(out[both, 0] / sound[both, 0], out[both, 1] / sound[both, 1], atol=1e-3)


def test_a_quiet_stereo_mix_is_kept_sample_for_sample(tmp_path, monkeypatch):
    tap, clock = EncoderTap(), Clock()
    monkeypatch.setattr(audio_file, "_new_encoder", lambda quality: tap)
    audio = open_file(tmp_path, "music", clock)
    sound, voice = sides(tone(440, 2, 0.3), tone(700, 2, 0.1)), tone(1000, 2, 0.2)
    feed(audio, clock, **{PC_AUDIO: sound, MICROPHONE: voice})
    audio.close()
    kept = np.frombuffer(bytes(tap.pcm), dtype=np.int16).reshape(-1, 2) / FULL_SCALE
    expected = (sound + voice[:, None])[audio_file.START_DELAY_SAMPLES:]
    assert np.allclose(kept[:len(expected)], expected, atol=2 / FULL_SCALE)


def test_what_comes_too_late_is_left_out_of_a_stereo_mix_too():
    mixer = Mixer(channels=2)
    assert mixer.take(100).shape == (100, 2)
    mixer.add(50, np.full((100, 2), 0.5, np.float32))
    mixer.add(150, np.full(100, 0.25, np.float32))
    out = mixer.take(200)
    assert out.shape == (100, 2) and np.allclose(out[:50], 0.5) and np.allclose(out[50:], 0.25) and mixer.furthest == 250


@full
def test_low_disk_space_stops_it_with_a_notice_and_what_was_written_stays(tmp_path, quality):
    clock, notices, free = Clock(), [], {"bytes": 10 * MIN_FREE_BYTES}
    audio = open_file(tmp_path, quality, clock, notices, free=lambda folder: free["bytes"])
    feed(audio, clock, **{PC_AUDIO: sides(tone(440, 2), tone(440, 2))})
    free["bytes"] = MIN_FREE_BYTES - 1
    feed(audio, clock, **{PC_AUDIO: sides(tone(440, 1), tone(440, 1))})
    size = (tmp_path / NAME).stat().st_size
    audio.close()
    assert [notice.kind for notice in notices] == [SAVING_STOPPED] and (tmp_path / NAME).stat().st_size == size > 0


@needs_ffmpeg
@full
def test_a_folder_lost_mid_session_goes_on_in_the_default_one_in_the_same_quality(tmp_path, monkeypatch, quality):
    chosen, default, notices, drive = tmp_path / "usb", tmp_path / "default", [], {"lost": False}
    chosen.mkdir()
    real = audio_file._create
    monkeypatch.setattr(audio_file, "_create", lambda path: LosableFile(real(path), drive) if path.parent == chosen else real(path))
    clock = Clock()
    audio = open_file(chosen, quality, clock, notices, default, now=lambda: datetime(2026, 12, 8, 14, 20, 5))
    feed(audio, clock, **{PC_AUDIO: np.zeros((4 * RATE, 2), np.float32)})
    drive["lost"] = True
    feed(audio, clock, **{PC_AUDIO: np.zeros((RATE // 2, 2), np.float32)})
    feed(audio, clock, **{PC_AUDIO: np.concatenate([sides(tone(1000, 0.05), np.zeros(2400)), np.zeros((3 * RATE, 2), np.float32)])})
    audio.close()
    assert [notice.kind for notice in notices] == [SAVING_MOVED]
    heard = np.abs(decode(default / "2026-12-08_14-20.mp3"))
    assert abs(int(np.argmax(heard[:, 0] > 0.1)) - round((4.5 - (4.0 - LAG_SECONDS)) * RATE)) <= 0.05 * RATE
    assert heard[:, 1].max() < 0.05


@needs_ffmpeg
@full
def test_a_process_killed_mid_session_leaves_a_file_that_plays_to_within_2_seconds_of_the_kill(tmp_path, quality):
    script = KILLED_RECORDER.replace("10 ** 12)", f"10 ** 12, quality={quality!r})").replace("import AudioFile, RATE", "import AudioFile")
    script = script.replace("* RATE", "* audio.rate").replace("np.full(due - sent,", "np.full((due - sent, 2),")
    recorder = subprocess.Popen([sys.executable, "-c", script, str(tmp_path)], stdout=subprocess.PIPE, text=True)
    try:
        assert recorder.stdout.readline().strip() == "recording"
    finally:
        recorder.kill()
        recorder.wait()
    assert len(decode(tmp_path / NAME)) / RATE >= 2.0


@every
def test_the_file_s_places_are_counted_in_its_own_samples(tmp_path, quality):
    clock = Clock()
    audio = open_file(tmp_path, quality, clock)
    clock.now += 3.0
    audio.write_ready()
    assert audio.rate == QUALITIES[quality].rate and audio.written_until == 2 * audio.rate
    audio.close()
