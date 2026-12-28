"""F2 (docs/read-aloud.md): Windows' simple player, on the real default output, with silence only."""

import time

import pytest

from realtime_subtitles.audio.core_audio import audio_state, run_on_com_thread
from realtime_subtitles.speech.player import WaveOut
from realtime_subtitles.speech.voices import Sound


def silence(seconds: float) -> Sound:
    return Sound(b"\0\0" * int(16000 * seconds), 16000, 1, 16)


@pytest.fixture
def player():
    try:
        made = WaveOut(silence(0))
    except OSError:
        pytest.skip("this PC has no output now")
    yield made
    made.close()


def test_it_plays_what_it_is_given_in_order_and_says_what_still_waits(player):
    began = time.monotonic()
    player.play(silence(0.3).samples)
    player.play(silence(0.3).samples)
    assert player.waiting() == 2
    while player.waiting():
        assert time.monotonic() - began < 5, "it never finished"
        time.sleep(0.01)
    assert time.monotonic() - began > 0.5


def test_closing_stops_at_once_and_changes_no_device(player):
    before = run_on_com_thread(audio_state)
    player.play(silence(30).samples)
    time.sleep(0.2)
    began = time.monotonic()
    player.close()
    assert time.monotonic() - began < 0.3 and player.waiting() == 0
    player.close()  # a second time does nothing
    assert run_on_com_thread(audio_state) == before  # volume, mute, format and Windows' defaults (B3)
