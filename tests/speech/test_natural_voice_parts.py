"""In which parts the natural voice says a sentence: soon, without a gap, sharing words (docs/natural-voice.md F3)."""

from collections import OrderedDict
from types import SimpleNamespace

import numpy as np
import pytest

from realtime_subtitles.speech import natural_voice
from realtime_subtitles.speech.natural_voice import (FIRST_SECONDS, MAKING, MOST_SOUNDS, PAUSES, SHARED_WORDS, SOUNDS_A_SECOND, STARTING,
                                                     NaturalVoice, Saying, next_part, rate_of)

LONG = "wˈʌn tˈu θɹˈi fˈɔɹ fˈIv sˈɪks, " * 3 + "sˈɛvən ˈAt nˈIn tˈɛn ænd ɪlˈɛvən twˈɛlv sˈɛvən ˈAt nˈIn ænd tˈɛn sˈɛvən ˈAt."
PLAIN = "sˈɛvən ˈAt nˈIn tˈɛn ænd ɪlˈɛvən twˈɛlv " * 4 + "ˈAt."  # no comma


def parts(sounds, ahead=None, making=MAKING, slowly=False):
    """[(part, sounds shared with the one before, seconds of silence before it)], as an idle PC would make and play them
    when ahead is None."""
    out, shared, waiting = [], 0, 0.0
    a_second = SOUNDS_A_SECOND * rate_of(slowly)
    while sounds:
        part, sounds, next_shared = next_part(sounds, waiting if ahead is None else ahead, making, slowly, shared > 0)
        took = STARTING + making * len(part) / a_second
        out.append((part, shared, max(0.0, took - waiting)))
        waiting = max(0.0, waiting - took) + (len(part) - next_shared) / a_second
        shared = next_shared
    return out


@pytest.mark.parametrize("sounds", [LONG, "wˈʌn.", "word " * 300 + "end.", "x" * 1000, "wˈʌn ænd " * 200 + "tˈu.", "x" * 390 + " y" * 90])
@pytest.mark.parametrize("ahead", [0.0, 3.0, 30.0])
def test_nothing_is_lost_and_no_part_is_more_than_the_model_takes(sounds, ahead):
    said = ""
    for part, shared, _ in parts(sounds, ahead):
        assert 0 < len(part) <= MOST_SOUNDS and (not shared or said.endswith(part[:shared]))
        said += part[shared:]
    assert said.replace(" ", "") == sounds.replace(" ", "")


def test_a_short_sentence_stays_whole():
    assert next_part("wˈʌn tˈu, θɹˈi.", 0.0, MAKING, False, False) == ("wˈʌn tˈu, θɹˈi.", "", 0)


def test_a_long_one_shares_whole_words():
    part, rest, shared = next_part(PLAIN, 0.0, MAKING, False, False)
    assert shared and len(part[-shared:].split()) >= SHARED_WORDS and rest.startswith(part[-shared:]) and part[-shared - 1] == " "


@pytest.mark.parametrize("ahead", [0.0, 1.5, 3.0, 5.0])
@pytest.mark.parametrize("making", [MAKING, 0.85, 1.0, 1.2])
@pytest.mark.parametrize("comma", range(20, 110, 6))
def test_a_pause_is_never_inside_the_shared_words(ahead, making, comma):
    """How long the voice pauses is not known, so the join missed its place there and said words twice (2027-01-03)."""
    place = PLAIN.index(" ", comma)
    for inside in (False, True):
        part, _, shared = next_part(PLAIN[:place] + "," + PLAIN[place:], ahead, making, False, inside)
        assert not shared or not any(pause in part[-shared:] for pause in PAUSES)


@pytest.mark.parametrize("making", [MAKING, 0.75, 0.85, 1.0, 1.2])
@pytest.mark.parametrize("before", range(3, 9))
def test_a_very_short_phrase_stays_with_the_words_before_it(making, before):
    """Said first in a part, "the day," sounded as if it did not belong to the sentence (Josh, 2027-01-03)."""
    sounds = "sˈɛvən ˈAt nˈIn " * before + "ˈAt: ðə dˈA, sˈɛvən ˈAt nˈIn tˈɛn ænd ɪlˈɛvən, ænd twˈɛlv sˈɛvən ˈAt nˈIn."
    assert not any(part.startswith("ðə dˈA,") for part, _, _ in parts(sounds, making=making))


@pytest.mark.parametrize("making", [0.85, 1.0, 1.2])
@pytest.mark.parametrize("phrases", [1, 2, 3])
def test_on_a_slow_pc_the_silence_falls_at_a_comma(making, phrases):
    sounds = ", ".join(["sˈɛvən ˈAt nˈIn tˈɛn ænd ɪlˈɛvən twˈɛlv " * 2 + "ænd tˈɛn"] * phrases) + "."
    made = parts(sounds, making=making)
    assert all(silence < 0.1 for _, shared, silence in made[1:] if shared)


@pytest.mark.parametrize("lasts", range(2, 16))
@pytest.mark.parametrize("slowly", [False, True])
def test_on_an_idle_pc_it_starts_soon_and_has_no_gap(lasts, slowly):
    """lasts: the sentence's seconds. A longer one can fall behind: every part says a second twice."""
    made = parts("sˈɛvən ˈAt nˈIn " * round(lasts * SOUNDS_A_SECOND * rate_of(slowly) / 16) + "tˈɛn.", slowly=slowly)
    assert made[0][2] <= STARTING + MAKING * (FIRST_SECONDS + 2.0)
    assert all(silence < 0.2 for _, _, silence in made[1:])


def test_the_more_sound_is_waiting_the_longer_the_next_part():
    assert len(next_part(LONG, 0.0, MAKING, False, True)[0]) < len(next_part(LONG, 4.0, MAKING, False, True)[0]) < len(LONG)
    assert next_part(LONG, 30.0, MAKING, False, True)[0] == LONG


def test_on_a_busier_pc_the_parts_are_shorter():
    assert len(next_part(LONG, 4.0, 1.2, False, True)[0]) < len(next_part(LONG, 4.0, MAKING, False, True)[0])


@pytest.fixture
def voice(monkeypatch):
    """A voice with a model that hums for as long as the sounds last."""
    bare, asked = object.__new__(NaturalVoice), []

    def generate(text, how):
        asked.append("".join(map(chr, how.phoneme_codepoints[0])))
        length = round(24000 * len(asked[-1]) / SOUNDS_A_SECOND / how.speed)
        return SimpleNamespace(samples=0.2 * np.sin(np.arange(length) / 20), sample_rate=24000)

    bare._tts, bare._sherpa = SimpleNamespace(generate=generate), SimpleNamespace(GenerationConfig=SimpleNamespace)
    bare._made, bare.making = OrderedDict(), MAKING
    return bare, asked


def say(voice, sounds, slowly=False):
    saying, lasted = Saying(sounds, slowly), 0.0
    while saying.rest:
        lasted += voice.speak(saying, lasted)[0].seconds
    return lasted


def test_heard_again_it_is_not_made_again(voice):
    one, asked = voice
    first = say(one, LONG)
    count = len(asked)
    assert count > 1 and say(one, LONG) == first and len(asked) == count
    assert one.speak(Saying(LONG), 0.0)[1] == 0.0  # so a repeat never counts as a slow reading
    say(one, LONG, slowly=True)
    assert len(asked) > count


def test_normal_is_a_little_slower_than_the_model_and_slow_slower_still():
    assert (rate_of(False), rate_of(True)) == (0.9, 0.7)


def test_only_the_last_minute_is_kept(voice, monkeypatch):
    one, asked = voice
    monkeypatch.setattr(natural_voice, "KEPT_SECONDS", 5)
    for number in range(20):
        say(one, f"wˈʌn tˈu {number}.")
    assert 1 <= len(one._made) < 10


def test_the_shared_words_are_said_once(voice):
    one, _ = voice
    assert say(one, LONG) == pytest.approx((len(LONG) / SOUNDS_A_SECOND + natural_voice.PAUSE_SECONDS) / 0.9, abs=1.0)
