"""The direction rule for mixed lines (TR3; M4 gate), on fixed strings."""

import pytest

from realtime_subtitles.translation.direction import Targets, direction

PAIR = ("en", "zh")

CASES = [
    # (case, final, recognizer's guess, same source's previous language, source language)
    ("the TR3 example: 5 Chinese characters against 2 English words", "这个 PR 我等下 review", "", "", "zh"),
    ("plain English", "I'll review this PR in a moment.", "", "", "en"),
    ("plain Chinese", "好的，我们开始吧。", "", "", "zh"),
    ("more English words than Chinese characters", "PR review 好", "", "", "en"),
    ("a short English reply", "OK", "", "zh", "en"),
    ("a short Chinese reply", "好的", "", "en", "zh"),
    ("an apostrophe keeps one word", "don't 好的", "", "en", "zh"),
    ("numbers are not English words", "2026 年", "", "en", "zh"),
    # a tie: the recognizer's guess first, then the same source's previous line, then Chinese
    ("a tie goes to the recognizer's guess", "OK 好", "en", "zh", "en"),
    ("a tie with no guess follows the previous line", "OK 好", "", "en", "en"),
    ("a tie with no guess and no previous line counts as Chinese", "OK 好", "", "", "zh"),
    ("nothing in either language is a tie", "123 456", "", "en", "en"),
    ("a guess outside the pair is no guess", "OK 好", "ja", "", "zh"),
]


@pytest.mark.parametrize("case, final, guess, previous, source", CASES, ids=[c[0] for c in CASES])
def test_the_larger_count_names_the_source_language(case, final, guess, previous, source):
    target = "zh" if source == "en" else "en"
    assert direction(final, PAIR, guess, previous) == (source, target)


@pytest.mark.parametrize("line, yours, second, into", [
    ("ja", "fr", "en", "fr"),  # any other language goes into yours
    ("fr", "fr", "en", "en"),  # yours goes into the second one
    ("fr", "fr", "", ""),  # with no second one, nowhere: no request
    ("fr-CA", "fr", "en", "en"),  # a variant of yours is yours
    ("zh-Hans", "zh-Hant", "en", "en"),  # Chinese is never "translated" between its two scripts
    ("en", "zh-Hans", "en", "zh-Hans"), ("zh-Hans", "zh-Hans", "en", "en"),  # as before issue #2
    ("", "fr", "en", "fr")])  # not known yet
def test_a_line_goes_into_your_language_or_into_the_second_when_it_is_already_yours(line, yours, second, into):
    """Issue #2, PRD F3."""
    assert Targets(yours, second).for_language(line) == into


def test_the_tr3_example_is_translated_into_english():
    assert direction("这个 PR 我等下 review", PAIR) == ("zh", "en")
