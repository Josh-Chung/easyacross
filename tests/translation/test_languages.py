"""The languages a line can go into, and what the [languages] settings choose (issue #2, PRD F1-F2)."""

import pytest

from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.infra.wording import ENGLISH as ENGLISH_INTERFACE, SIMPLIFIED, TRADITIONAL
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.recognition.models import load_model_spec
from realtime_subtitles.translation import choices
from realtime_subtitles.translation.direction import Targets
from realtime_subtitles.translation.languages import from_windows, languages, same_language


def chosen(**values) -> dict:
    return {**load_defaults()["languages"], **values}


def test_the_list_holds_every_offered_language_with_its_names_and_direction():
    listed = languages()
    assert len(listed) == 154 and not {"tlh-Piqd", "mn-Mong"} & set(listed)  # neither can be shown in the window
    assert sum(language.right_to_left for language in listed.values()) == 11
    assert all(language.code == code and language.own_name and language.english for code, language in listed.items())
    japanese, french = listed["ja"], listed["fr"]
    assert (japanese.own_name, japanese.name(ENGLISH_INTERFACE), japanese.name(SIMPLIFIED), japanese.name(TRADITIONAL)) == \
        ("日本語", "Japanese", "日语", "日文")
    assert french.own_name == "Français" and not french.right_to_left and listed["ar"].right_to_left


def test_a_language_without_a_chinese_name_shows_its_own():
    unnamed = [language for language in languages().values() if not language.simplified]
    assert len(unnamed) == 30  # Microsoft's 31 less Mongolian in its traditional script, left out
    assert all(language.name(SIMPLIFIED) == language.name(TRADITIONAL) == language.own_name for language in unnamed)


def test_every_spoken_language_of_the_new_model_is_on_the_list():
    assert set(load_model_spec("nemotron-3.5-asr-streaming-0.6b-560ms").languages) <= set(languages())


@pytest.mark.parametrize("one, other, same", [
    ("zh-Hans", "zh-Hant", True), ("pt", "pt-PT", True), ("fr-CA", "fr", True), ("en", "en", True), ("en", "EN", True),
    ("ja", "ko", False), ("zh-Hans", "yue", False), ("", "en", False), ("", "", False)])
def test_variants_count_as_one_language(one, other, same):
    assert same_language(one, other) is same


@pytest.mark.parametrize("windows, code", [
    ("ja-JP", "ja"), ("en-US", "en"), ("zh-CN", "zh-Hans"), ("zh-SG", "zh-Hans"), ("zh-TW", "zh-Hant"), ("zh-HK", "zh-Hant"),
    ("zh-MO", "zh-Hant"), ("zh-Hant-TW", "zh-Hant"), ("pt-PT", "pt-PT"), ("pt-BR", "pt"), ("fr-CA", "fr-CA"), ("fr-FR", "fr"),
    ("nb-NO", "nb"), ("sr-Latn-RS", "sr-Latn"), ("mn-MN", "mn-Cyrl"), ("ca-ES-valencia", "ca"), ("br-FR", "en"), ("", "en")])
def test_windows_display_language_gives_the_first_value(windows, code):
    assert from_windows(windows) == code


@pytest.mark.parametrize("windows, yours, second, spoken", [
    ("zh-CN", "zh-Hans", "en", "en_zh"),  # as before issue #2
    ("en-US", "en", "", "en_zh"),
    ("fr-FR", "fr", "en", "detect"),
    ("", "en", "", "en_zh")])  # Windows cannot say
def test_a_new_user_starts_from_windows(windows, yours, second, spoken):
    assert choices.targets_from(chosen(), windows) == Targets(yours, second)
    assert [choices.spoken_from(chosen(), source, windows) for source in (PC_AUDIO, MICROPHONE)] == [spoken, spoken]


def test_a_choice_wins_over_windows_and_each_source_has_its_own():
    picked = chosen(translate_into="ko", second="ja", pc_audio="ja", microphone="en_zh")
    assert choices.targets_from(picked, "fr-FR") == Targets("ko", "ja")
    assert choices.spoken_from(picked, PC_AUDIO, "fr-FR") == "ja" and choices.spoken_from(picked, MICROPHONE, "fr-FR") == "en_zh"


@pytest.mark.parametrize("yours, second", [("fr", "off"), ("en", "automatic"), ("pt", "pt-PT"), ("zh-Hant", "zh-Hans")])
def test_a_second_language_that_is_off_or_the_same_as_yours_is_none(yours, second):
    assert choices.targets_from(chosen(translate_into=yours, second=second), "zh-CN") == Targets(yours, "")


def test_a_code_the_app_does_not_know_counts_as_not_chosen():
    broken = chosen(translate_into="xx", second="yy", pc_audio="zz")
    assert choices.targets_from(broken, "fr-FR") == Targets("fr", "en") and choices.spoken_from(broken, PC_AUDIO, "fr-FR") == "detect"


def test_the_choices_now_ask_windows(monkeypatch):
    monkeypatch.setattr(choices, "windows_display_language", lambda: "ja-JP")
    assert choices.targets_now(load_defaults()) == Targets("ja", "en")


def test_only_the_languages_a_speech_model_knows_count_as_a_spoken_choice():
    """Lines can go into 154 languages; a source can be told 15 of them."""
    assert choices.spoken_from(chosen(pc_audio="zu"), PC_AUDIO, "fr-FR") == choices.spoken_from(chosen(), PC_AUDIO, "fr-FR")
