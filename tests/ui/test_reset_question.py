"""Restore defaults, Reset all settings and the question before them (issue #9, docs/reset-settings.md F2-F4)."""

import copy

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QComboBox, QKeySequenceEdit, QLabel, QSlider, QSpinBox

from realtime_subtitles.app import reset
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.translation.quota import Usage
from realtime_subtitles.ui.settings_window import SettingsWindow
from tests.app.test_reset import another
from tests.ui.test_settings_window import NoKeys, QuietMeter

# in the defaults, but not on any page: the window's own, and what only the build decides
ELSEWHERE = {("window", "locked"), ("window", "shown"), ("window", "position"), ("translator", "paid_enabled"),
             ("echo_guard", "enabled"), ("echo_guard", "min_similarity"), ("echo_guard", "window_seconds"),
             ("echo_guard", "short_final_units"), ("recognition", "line_closing_silence"),
             ("lookups", "natural_voice_refused")}


@pytest.fixture
def opened(qapp):
    settings = copy.deepcopy(load_defaults())
    window = SettingsWindow(settings, pick_color=lambda color, label: "#123456", pick_folder=lambda folder: "E:/chosen",
                            list_devices=lambda: [], meter=QuietMeter(), keys=NoKeys(), usage=lambda: Usage(None))
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.asked = []
    window.reset_asked.connect(lambda names, labels: window.asked.append(names))

    def change(name, value):  # as the controller does it: kept, then told
        settings.setdefault(name[0], {})[name[1]] = value
        window.reflect(*name, value)

    window.change = change
    yield window
    window.close()


def page_of(window, title):
    return next(page for page in window.pages if page.title == title)


def test_the_pages_cover_every_setting_once(opened):
    """A setting added later, and forgotten here, fails this test."""
    covered = [name for page in opened.pages for name in page.resets]
    assert len(covered) == len(set(covered))
    assert set(covered) | ELSEWHERE == set(reset.every_setting()) and not set(covered) & ELSEWHERE


def test_every_control_of_a_page_changes_only_what_its_button_puts_back(opened):
    for page in opened.pages:
        if page is opened.presets:  # it changes no setting (issue #10)
            continue
        told = set()
        page.changed.connect(lambda section, key, value: told.add((section, key)))
        for box in page.findChildren(QCheckBox):
            box.setChecked(not box.isChecked())
        for box in page.findChildren(QComboBox):
            if box.count() > 1:
                other = (box.currentIndex() + 1) % box.count()
                box.setCurrentIndex(other)
                box.activated.emit(other)
        for number in (*page.findChildren(QSpinBox), *page.findChildren(QSlider)):
            number.setValue(number.maximum() if number.value() != number.maximum() else number.minimum())
        for number, edit in enumerate(page.findChildren(QKeySequenceEdit)):
            edit.setKeySequence(f"Ctrl+Shift+F{number + 1}")
        assert told and told <= set(page.resets), page.title


def test_a_button_is_gray_until_something_on_its_page_changes(opened):
    buttons = {page.title: page.restore_button for page in opened.pages if page is not opened.presets}
    assert not any(button.isEnabled() for button in buttons.values()) and not opened.reset_all_button.isEnabled()
    opened.change(("window", "line_pairs"), 5)
    assert [title for title, button in buttons.items() if button.isEnabled()] == ["Subtitles"]
    assert opened.reset_all_button.isEnabled()
    opened.change(("window", "line_pairs"), load_defaults()["window"]["line_pairs"])
    assert not buttons["Subtitles"].isEnabled() and not opened.reset_all_button.isEnabled()
    opened.change((reset.PLACES, "1920x1080@0,0*1"), [1, 2, 300, 400])  # only the full reset moves the window
    assert opened.reset_all_button.isEnabled() and not any(button.isEnabled() for button in buttons.values())


def shown(question):
    return [label.text() for label in question.findChildren(QLabel)]


def test_the_question_shows_each_change_and_only_restore_says_yes(opened):
    opened.change(("window", "line_pairs"), 5)
    opened.change(("window", "original_color"), "#ffd27f")
    opened.change(("lookups", "save"), True)  # another page's
    page = page_of(opened, "Subtitles")
    page.restore_button.click()
    words = shown(opened.question)
    assert "5  →  3" in words and "#FFD27F  →  Theme color" in words and not any("lookup" in word for word in words)
    assert opened.asked == []
    opened.question.cancel_button.click()
    assert opened.asked == []
    page.restore_button.click()
    opened.question.restore_button.click()
    assert [set(names) for names in opened.asked] == [set(page.resets)]


@pytest.mark.parametrize("key", [Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Space])
def test_esc_and_enter_leave_everything_as_it_is(opened, key):
    opened.change(("window", "line_pairs"), 5)
    opened.reset_all_button.click()
    question = opened.question
    answers = []
    question.finished.connect(answers.append)
    target = question if key == Qt.Key.Key_Escape else question.cancel_button
    assert question.cancel_button.isDefault() and not question.restore_button.autoDefault()
    QTest.keyClick(target, key)
    assert answers == [0] and opened.asked == []


def test_the_full_question_names_the_pages_the_language_the_window_and_what_stays(opened):
    opened.change(("languages", "translate_into"), "fr")
    opened.change(("cleanup", "repeats_and_fillers"), False)
    opened.change(("window", "locked"), True)
    opened.reset_all_button.click()
    words = shown(opened.question)
    assert "Sources, Languages" in words and any(word.startswith("French  →  Follow Windows (") for word in words)
    assert "Back to the bottom center, shown and unlocked" in words and any("your keys" in word for word in words)
    opened.question.restore_button.click()
    assert opened.asked == [None]


def test_a_file_being_recorded_is_said_to_stop(opened):
    for number, recording in enumerate((False, True)):
        opened.change(("audio_file", "enabled"), True)
        opened.set_running(recording)
        page_of(opened, "Saving").restore_button.click()
        assert any("saving stops now" in word for word in shown(opened.question)) is recording
        opened.question.reject()


def test_every_changed_setting_has_words_for_both_values(opened):
    for page in opened.pages:
        for name in page.resets:
            before, after = page.words(name, another(name)), page.words(name, load_defaults()[name[0]].get(name[1]))
            assert before and after and before != after, name
