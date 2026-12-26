"""The question "This sounds like Japanese. Switch?" while a source detects its language (issue #2, PRD F15)."""

from dataclasses import replace

import pytest

from realtime_subtitles.pipeline.coordinator import TRANSLATED, Line
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, FINAL, MICROPHONE, PC_AUDIO, RecognitionEvent
from realtime_subtitles.ui.offer_bar import OFFER_SECONDS
from tests.app.test_changing_languages import choosing  # noqa: F401
from tests.app.test_controller import app, settle  # noqa: F401
from tests.pipeline.test_line_language import CLEAR


@pytest.fixture
def detecting(choosing):  # noqa: F811
    """A running session whose sources detect their language, every model downloaded."""
    choosing.disk.gone.clear()
    choosing.settings["sources"] = {PC_AUDIO: True, MICROPHONE: True}
    choosing.settings["languages"].update({PC_AUDIO: DETECT, MICROPHONE: DETECT})
    choosing.window.set_locked(False)
    choosing.numbers = iter(range(1, 1000))
    choosing.start()
    return choosing


def hear(controller, language, source=PC_AUDIO, count=3, spoken=DETECT):
    for text in CLEAR[language][:count]:
        line = Line(next(controller.numbers), RecognitionEvent(FINAL, text, source, 0.0, 2.0, "", spoken))
        controller.line(line)
        controller.line(replace(line, translation="...", status=TRANSLATED))  # the same line, with its translation


def asked(controller):
    offer = controller.window.offer
    return "" if offer.isHidden() else offer.words.text()


def test_three_lines_bring_the_question_and_only_a_click_switches(detecting, qapp):
    hear(detecting, "ja", count=2)
    assert asked(detecting) == ""
    hear(detecting, "ja")
    assert asked(detecting) == "PC audio sounds like Japanese. Switch for better accuracy?"
    assert detecting.settings["languages"][PC_AUDIO] == DETECT
    detecting.window.offer.switch_button.click()
    settle(detecting, qapp)
    assert detecting.settings["languages"][PC_AUDIO] == "ja" and asked(detecting) == ""
    assert detecting.sessions.log[-1] == ("set_language", PC_AUDIO, "ja", 1)


def test_no_is_kept_for_that_source_and_language_until_the_app_closes(detecting, qapp):
    hear(detecting, "ja")
    detecting.window.offer.no_button.click()
    detecting.stop()
    detecting.start()
    hear(detecting, "ja")
    assert asked(detecting) == "" and detecting.settings["languages"][PC_AUDIO] == DETECT
    hear(detecting, "ja", MICROPHONE)
    assert asked(detecting).startswith("The microphone sounds like Japanese.")
    detecting.window.offer.no_button.click()
    hear(detecting, "ko")
    assert "Korean" in asked(detecting)
    settle(detecting, qapp)


def test_a_question_left_alone_goes_and_comes_again_only_in_the_next_session(detecting, qapp):
    hear(detecting, "fr")
    assert detecting.window.offer._timer.interval() == OFFER_SECONDS * 1000 and detecting.window.offer._timer.isActive()
    detecting.window.offer._timer.timeout.emit()
    hear(detecting, "fr")
    assert asked(detecting) == ""
    detecting.stop()
    detecting.start()
    hear(detecting, "fr")
    assert "French" in asked(detecting)
    settle(detecting, qapp)


def test_a_second_question_waits_for_the_first(detecting, qapp):
    hear(detecting, "ja")
    hear(detecting, "ko", MICROPHONE)
    assert "Japanese" in asked(detecting)
    detecting.window.offer.no_button.click()
    hear(detecting, "ko", MICROPHONE, count=1)
    assert asked(detecting).startswith("The microphone sounds like Korean.")
    settle(detecting, qapp)


def test_a_language_no_better_model_hears_or_a_chosen_one_brings_no_question(detecting, qapp):
    hear(detecting, "en")
    hear(detecting, "ja", spoken="ko")  # told Korean: the user has chosen
    assert asked(detecting) == ""
    settle(detecting, qapp)


def test_where_the_lighter_model_would_go_on_hearing_it_nothing_is_asked(detecting, qapp):
    detecting.settings["speech_models"]["two_at_once"] = "lighter"
    hear(detecting, "fr")  # beside a source that detects: a heavy mix
    assert asked(detecting) == ""
    settle(detecting, qapp)


def test_a_locked_window_asks_by_a_notice_whose_click_switches(detecting, qapp):
    detecting.set_locked(True)
    hear(detecting, "ja")
    assert asked(detecting) == ""
    assert detecting.messages[-1] == "PC audio sounds like Japanese. Click here to switch for better accuracy."
    detecting.tray.message_clicked.emit()
    settle(detecting, qapp)
    assert detecting.settings["languages"][PC_AUDIO] == "ja"


def test_locking_the_window_takes_the_question_away(detecting, qapp):
    hear(detecting, "ja")
    detecting.set_locked(True)
    assert asked(detecting) == ""
    settle(detecting, qapp)


@pytest.mark.parametrize("end", [lambda app: app.stop(), lambda app: app.set_source(PC_AUDIO, False),  # noqa: F811
                                 lambda app: app.set_language(PC_AUDIO, "ko")])  # noqa: F811
def test_the_question_goes_when_it_no_longer_holds(detecting, qapp, end):
    hear(detecting, "ja")
    end(detecting)
    assert asked(detecting) == ""
    before = detecting.settings["languages"][PC_AUDIO]
    detecting.tray.message_clicked.emit()  # nor does an old notice still act
    assert detecting.settings["languages"][PC_AUDIO] == before
    settle(detecting, qapp)


def test_switch_asks_for_the_download_first_and_then_switches(detecting, qapp):
    detecting.disk.gone.add(models.for_spoken("ja")[0].key)
    hear(detecting, "ja")
    detecting.window.offer.switch_button.click()
    assert detecting.asked and detecting.settings["languages"][PC_AUDIO] == DETECT
    detecting.disk.gone.clear()
    detecting.model_ready()
    settle(detecting, qapp)
    assert detecting.settings["languages"][PC_AUDIO] == "ja"
