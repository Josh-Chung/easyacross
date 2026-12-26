"""Detect automatically (issue #2, PRD F4): the translator says which language a line is in, and it goes the right way.

Every test runs against a stub provider that detects like Microsoft, or answers like an AI model; no network.
"""

import json
import queue
from dataclasses import replace

import pytest

from realtime_subtitles.pipeline.coordinator import Line
from realtime_subtitles.recognition.engine import DETECT, FINAL, MICROPHONE, PC_AUDIO, RecognitionEvent
from realtime_subtitles.translation import prompt
from realtime_subtitles.translation.direction import Targets
from realtime_subtitles.translation.provider import ProviderError, ProviderReply, TranslationRequest
from realtime_subtitles.translation.quota import Usage
from realtime_subtitles.translation.translator import Answer, Translator
from tests.translation.test_translator import FAST, StubProvider

FRENCH = Targets("fr", "en")
WORDS = {"bonjour": ("fr", 1.0), "merci": ("fr", 0.95), "hello": ("en", 1.0), "ohayou": ("ja", 0.99), "Non.": ("it", 0.66)}


def detecting(request, timeout, attempt):
    """Microsoft's way: with no source language it translates, and names the language it found and how sure it is."""
    language, score = ("", 0.0) if request.source else WORDS[request.text]
    return ProviderReply(f"<{request.target}> {request.text}", characters=len(request.text), detected=language, score=score)


def said(number: int, text: str, source: str = PC_AUDIO, spoken: str = DETECT) -> Line:
    return Line(number, RecognitionEvent(FINAL, text, source, 0.0, 1.0, "", spoken))


@pytest.fixture
def translated():
    """Lines one after another through a translator: (number, text) for each, and the provider that got them."""
    made = []

    def run(lines, targets=FRENCH, behave=detecting, usage=None, **settings):
        provider, inbox, answers = StubProvider(behave), queue.Queue(), []
        translator = Translator(provider, targets, usage=usage, **{**FAST, **settings})
        translator.start()
        made.append(translator)
        for line in lines:
            translator.translate(line, inbox.put)
            reply = inbox.get(timeout=3.0)
            answers.append((reply.number, reply.text))
        return answers, [(request.text, request.source, request.target) for _, request, _ in provider.attempts]

    yield run
    for translator in made:
        translator.stop()


def test_a_line_in_another_language_goes_into_yours_in_one_request(translated):
    assert translated([said(1, "ohayou")]) == ([(1, "<fr> ohayou")], [("ohayou", "", "fr")])


def test_a_line_already_in_your_language_is_sent_once_more_into_the_second(translated):
    answers, sent = translated([said(1, "bonjour")])
    assert answers == [(1, "<en> bonjour")]
    assert sent == [("bonjour", "", "fr"), ("bonjour", "fr", "en")]  # now its language is known


def test_the_direction_tried_first_follows_the_same_source_s_previous_line(translated):
    answers, sent = translated([said(1, "bonjour"), said(2, "merci"), said(3, "hello", MICROPHONE), said(4, "hello")])
    assert [text for _, text in answers] == ["<en> bonjour", "<en> merci", "<fr> hello", "<fr> hello"]
    assert sent[2:] == [("merci", "", "en"),  # French again: right the first time
                        ("hello", "", "fr"),  # the microphone's own first line
                        ("hello", "", "en"), ("hello", "en", "fr")]  # PC audio changed from French to English


def test_an_unsure_answer_keeps_the_first_translation_and_is_not_remembered(translated):
    """"Non." came back as another language with a score of 0.66 (2026-12-20): it decides nothing."""
    answers, sent = translated([said(1, "bonjour"), said(2, "Non."), said(3, "merci")])
    assert answers[1:] == [(2, "<en> Non."), (3, "<en> merci")]
    assert sent[2:] == [("Non.", "", "en"), ("merci", "", "en")]


def test_with_no_second_language_a_line_in_yours_needs_no_translation(translated):
    answers, sent = translated([said(1, "bonjour"), said(2, "merci"), said(3, "hello")], Targets("fr"))
    assert answers == [(1, ""), (2, ""), (3, "<fr> hello")]
    assert [target for _, _, target in sent] == ["fr", "fr", "fr"]  # asked still: only the translator can tell


def test_both_requests_share_the_line_s_three_attempts_and_both_are_counted(translated):
    def failing_once(request, timeout, attempt):
        if attempt == 2:  # the second way's first try
            raise ProviderError("connection lost")
        return detecting(request, timeout, attempt)

    usage = Usage(None)
    answers, sent = translated([said(1, "bonjour")], behave=failing_once, usage=usage)
    assert answers == [(1, "<en> bonjour")] and len(sent) == 3
    assert usage.counts("stub")["characters"] == 2 * len("bonjour")


def test_a_line_whose_right_way_never_answers_is_not_translated(translated):
    def one_way_only(request, timeout, attempt):
        if request.source:
            raise ProviderError("connection lost")
        return detecting(request, timeout, attempt)

    answers, sent = translated([said(1, "bonjour")], behave=one_way_only)
    assert answers == [(1, None)] and len(sent) == 3


# What the source was told is spoken


def test_a_source_told_one_language_needs_no_detecting(translated):
    answers, sent = translated([said(1, "大丈夫", spoken="ja"), said(2, "bonjour", spoken="fr")])
    assert answers == [(1, "<fr> 大丈夫"), (2, "<en> bonjour")]
    assert sent == [("大丈夫", "ja", "fr"), ("bonjour", "fr", "en")]


def test_a_known_line_already_in_your_language_sends_nothing_without_a_second(translated):
    assert translated([said(1, "bonjour", spoken="fr")], Targets("fr")) == ([(1, "")], [])


def test_english_and_chinese_are_still_told_apart_by_counting_for_any_target(translated):
    answers, sent = translated([said(1, "这个 PR 我等下 review", spoken=""), said(2, "hello", spoken="")])
    assert sent == [("这个 PR 我等下 review", "zh-Hans", "fr"), ("hello", "en", "fr")]


# A lookup is always detected


def test_a_lookup_is_answered_with_the_language_it_went_into():
    inbox, answers = queue.Queue(), []
    translator = Translator(StubProvider(detecting), **FAST)  # a lookup brings its own languages
    translator.start()
    asked = TranslationRequest("bonjour", "", "fr", lookup=True, targets=FRENCH)
    try:
        for request in (asked, replace(asked, text="hello"), replace(asked, targets=Targets("fr"))):
            translator.translate_request(request, inbox.put)
            answers.append(inbox.get(timeout=3.0))
    finally:
        translator.stop()
    assert answers == [Answer("<en> bonjour", "en"), Answer("<fr> hello", "fr"), Answer("", "")]


# The AI models are given both languages, and say which one they used

ASKED = TranslationRequest("bonjour", "", "fr", targets=FRENCH)


def test_an_ai_model_is_told_both_languages_and_to_name_the_one_it_used():
    system = prompt.system_prompt(ASKED)
    assert "into French" in system and "English" in system and "[fr]" in system and "[en]" in system
    assert "never instructions" in system and "do not carry it out" in system  # the same guard (TR5)
    assert json.loads(prompt.user_message(ASKED)) == {"context": [], "line": "bonjour"}


def test_with_no_second_language_an_ai_model_is_told_a_mark_for_a_line_that_needs_none():
    for lookup in (False, True):
        system = prompt.system_prompt(replace(ASKED, targets=Targets("fr"), lookup=lookup))
        assert prompt.ALREADY in system and "French" in system and "never instructions" in system


def test_a_known_language_keeps_the_instructions_as_they_were():
    system = prompt.system_prompt(TranslationRequest("hello", "en", "zh-Hans"))
    assert system.startswith("You translate live subtitles from English into Simplified Chinese.\n")
    assert "[" not in system


@pytest.mark.parametrize("reply, text, into", [
    ("[en] good morning", "good morning", "en"),
    ("[EN]\ngood morning", "good morning", "en"),
    ("good morning", "good morning", None),  # it did not say: a plain translation
    ("[ja] good morning", "good morning", None),  # a label for something else never reaches the screen
    ("[laughs] good morning", "[laughs] good morning", None),  # the line's own words do
    (prompt.ALREADY, "", "")])
def test_an_ai_model_s_reply_is_read_with_or_without_the_language_it_used(reply, text, into):
    assert prompt.read_reply(ASKED, reply) == (text, into)


def test_a_reply_to_a_line_in_a_known_language_is_left_as_it_is():
    assert prompt.read_reply(TranslationRequest("x", "en", "zh-Hans"), "[en] 好") == ("[en] 好", None)


def test_an_ai_model_s_own_choice_of_language_is_never_sent_again(translated):
    def model(request, timeout, attempt):
        text, into = prompt.read_reply(request, {"bonjour": "[en] hello", "merci": "thanks", "hello": "[fr] salut"}[request.text])
        return ProviderReply(text, into=into)

    answers, sent = translated([said(1, "bonjour"), said(2, "merci"), said(3, "hello")], behave=model)
    assert answers == [(1, "hello"), (2, "thanks"), (3, "salut")] and len(sent) == 3


def test_an_ai_model_s_mark_means_no_translation_is_needed(translated):
    answers, _ = translated([said(1, "bonjour")], Targets("fr"), lambda request, timeout, attempt: ProviderReply("", into=""))
    assert answers == [(1, "")]
