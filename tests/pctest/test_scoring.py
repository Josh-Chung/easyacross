"""Mixed error rate: per character on Chinese, per word on English (RE4)."""

import pytest

from realtime_subtitles.pctest.scoring import Score, first_units_right, score, tokens


def test_chinese_counts_by_character_and_english_by_word():
    assert tokens("这个 PR 我等下 review") == ["这", "个", "pr", "我", "等", "下", "review"]


def test_punctuation_case_and_full_width_letters_are_ignored():
    assert tokens("Hello, World! 你好。ＰＲ “I’m” fine.") == ["hello", "world", "你", "好", "pr", "i'm", "fine"]


def test_japanese_and_korean_count_by_character_and_other_scripts_by_word():
    """Issue #2, as the new model's maker counts them: characters for Japanese and Korean, words otherwise."""
    assert tokens("東京へ、行きます。") == ["東", "京", "へ", "行", "き", "ま", "す"]
    assert tokens("안녕 하세요.") == ["안", "녕", "하", "세", "요"]
    assert tokens("L’été, c'est déjà fini !") == ["l'été", "c'est", "déjà", "fini"]
    assert tokens("Это русский, 3 слова") == ["это", "русский", "3", "слова"]
    assert tokens("यह हिंदी है।") == ["यह", "हिंदी", "है"]  # vowel signs stay inside their word


def test_the_first_units_are_judged_apart_from_the_rest():
    assert first_units_right("東京へ行きます", "東京へ行った", 4) == 4
    assert first_units_right("東京へ行きます", "行きます", 4) == 1  # the pause ate the first three
    assert first_units_right("東京へ行きます", "", 4) == 0
    assert first_units_right("東京へ行きます", "え東京へ行きます", 4) == 3  # a word that was not said counts against them


def test_an_exact_match_scores_zero():
    assert score("这个 PR 我等下 review", "这个PR我等下review。").rate == 0


def test_an_inserted_character_is_one_error_over_the_reference_length():
    assert score("这个 PR 我等下 review", "这个 PR 我等一下 review") == Score(errors=1, reference_tokens=7)


def test_a_wrong_english_word_is_one_error_not_one_per_letter():
    assert score("Four score and seven years", "for score and seven years").rate == pytest.approx(1 / 5)


def test_an_empty_hypothesis_misses_every_token():
    assert score("我在年轻时候", "").rate == 1


def test_scores_add_up_across_files_by_tokens_not_by_averaging_rates():
    total = score("一二三四", "一二三") + score("a b", "x y")
    assert total == Score(errors=3, reference_tokens=6) and total.rate == pytest.approx(0.5)


def test_an_empty_reference_is_refused():
    with pytest.raises(ValueError):
        score("。", "anything")
