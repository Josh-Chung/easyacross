"""In which parts the natural voice says a sentence: soon at first, then without a gap (docs/natural-voice.md F3)."""

import pytest

from realtime_subtitles.speech.natural_voice import FIRST_SECONDS, MAKING, MOST_SOUNDS, NaturalVoice, breaks_before, seconds_of

LONG = "wˈʌn tˈu θɹˈi fˈɔɹ fˈIv sˈɪks, " * 3 + "sˈɛvən ˈAt nˈIn tˈɛn ænd ɪlˈɛvən twˈɛlv sˈɛvən ˈAt nˈIn ænd tˈɛn sˈɛvən ˈAt."


@pytest.fixture
def voice():
    bare = object.__new__(NaturalVoice)
    bare._soft, bare.making = breaks_before({"ænd"}), MAKING
    return bare


def parts(voice, sounds, ahead):
    out = []
    while sounds:
        part, sounds = voice.part_of(sounds, ahead)
        out.append(part)
    return out


@pytest.mark.parametrize("sounds", [LONG, "wˈʌn.", "word " * 300 + "end.", "x" * 1000, "wˈʌn ænd " * 200 + "tˈu."])
@pytest.mark.parametrize("ahead", [0.0, 3.0, 30.0])
def test_nothing_is_lost_and_no_part_is_more_than_the_model_takes(voice, sounds, ahead):
    cut = parts(voice, sounds, ahead)
    assert " ".join(cut).replace(" ", "") == sounds.replace(" ", "") and all(0 < len(part) <= MOST_SOUNDS for part in cut)


def test_a_short_sentence_stays_whole_and_a_long_one_begins_short_at_a_comma(voice):
    assert voice.part_of("wˈʌn tˈu, θɹˈi.", 0.0) == ("wˈʌn tˈu, θɹˈi.", "")
    first, rest = voice.part_of(LONG, 0.0)
    assert first.endswith(",") and seconds_of(first) <= FIRST_SECONDS and rest


def test_the_more_sound_is_waiting_the_longer_the_next_part(voice):
    assert len(voice.part_of(LONG, 0.0)[0]) < len(voice.part_of(LONG, 3.0)[0]) < len(voice.part_of(LONG, 30.0)[0]) == len(LONG)


def test_on_a_busier_pc_the_parts_are_shorter(voice):
    idle = voice.part_of(LONG, 3.0)[0]
    voice.making = 1.2
    assert len(voice.part_of(LONG, 3.0)[0]) < len(idle)


def test_without_a_comma_it_breaks_before_a_joining_word(voice):
    first, rest = voice.part_of("sˈɛvən ˈAt nˈIn tˈɛn sˈɛvən ænd ɪlˈɛvən twˈɛlv sˈɛvən ˈAt nˈIn tˈɛn sˈɛvən ˈAt sˈɛvən.", 0.0)
    assert first.endswith("sˈɛvən") and rest.startswith("ænd")
