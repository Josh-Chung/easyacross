"""The speaker buttons of the popup and the history (docs/read-aloud.md F3, F6 of the URD's success criteria)."""

from datetime import datetime

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QEnterEvent, QFocusEvent
from PySide6.QtTest import QTest

from realtime_subtitles.app.lookups import (ALREADY_YOURS, NOT_TRANSLATED, PRIVATE, TRANSLATED, TRANSLATING, LookupState)
from realtime_subtitles.app.read_aloud import ReadAloud
from realtime_subtitles.lookup.history import Lookup
from realtime_subtitles.speech.voices import Voice, voice_for
from realtime_subtitles.ui.lookup_history import LookupHistoryWindow
from realtime_subtitles.ui.lookup_popup import LookupPopup

VOICES = [Voice("zira", "Zira", "en-US"), Voice("huihui", "Huihui", "zh-CN")]
LONG = "\n".join(f"line {number}" for number in range(12))


class FakeReader:
    """Reads until told to stop, or until end()."""

    def __init__(self, own_voice, changed, failed, natural=None):
        self.key, self._changed, self.fail, self.read_texts, self.installed = None, changed, failed, [], list(VOICES)
        self.voices_changed, self.closed, self.silent = lambda: None, False, False

    def voice_for(self, language):
        return voice_for(language, self.installed, "zira")

    def refresh(self):
        self.voices_changed()

    def read(self, key, text, language, slowly):
        self.key = key
        self.read_texts.append((text, language, slowly))
        self._changed(key)

    def stop(self):
        if self.key is not None:
            self.end()

    def end(self):
        self.key = None
        self._changed(None)

    def close(self):
        self.closed = True


@pytest.fixture
def aloud(qapp):
    made = ReadAloud(None, slowly=False, make_reader=FakeReader)
    made.reader = made._reader
    yield made
    made.deleteLater()


@pytest.fixture
def popup(aloud):
    made = LookupPopup(copy=lambda text: None, give_back=lambda: None, aloud=aloud)
    yield made
    made.close()
    made.deleteLater()


@pytest.fixture
def history(aloud):
    made = LookupHistoryWindow(copy=lambda text: None, aloud=aloud)
    yield made
    made.close()
    made.deleteLater()


def translated(number=1, text="look this up", language="en", translation="查一下", into="zh-Hans") -> LookupState:
    return LookupState(number, TRANSLATED, text, translation, into, language=language)


class Natural:
    def __init__(self):
        self.on, self.near = True, []

    def is_for(self, text, language):
        return False

    def reads(self, text, language):
        return False

    def prepare(self, text, language):
        self.near.append((text, language))


def click(button) -> None:
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def entry(second=0, text="look this up", translation="查一下") -> Lookup:
    return Lookup(datetime(2026, 12, 29, 14, 0, second), text, translation, "en", "zh-Hans")


def test_each_button_reads_its_own_text_whole_in_its_own_language(popup, aloud):
    popup.show_state(translated(text=LONG))
    click(popup.read_selected)
    click(popup.read_translation)
    assert aloud.reader.read_texts == [(LONG, "en", False), ("查一下", "zh-Hans", False)]


def test_nothing_is_read_without_a_click(popup, history, aloud):
    popup.show_state(translated())
    popup.show()
    history.open([entry()])
    assert aloud.reader.read_texts == []


def test_the_button_that_reads_stops_it_and_its_name_says_which(popup, aloud):
    popup.show_state(translated())
    names = popup.read_selected.accessibleName(), popup.read_translation.accessibleName()
    assert names == ("Read the selected text aloud", "Read the translation aloud")
    click(popup.read_selected)
    assert popup.read_selected.accessibleName() == popup.read_selected.toolTip() == "Stop reading"
    assert popup.read_translation.accessibleName() == names[1]
    click(popup.read_selected)
    assert aloud.reader.key is None and popup.read_selected.accessibleName() == names[0]
    click(popup.read_selected)
    aloud.reader.end()  # it came to its end by itself
    assert popup.read_selected.accessibleName() == names[0]


def test_the_keyboard_reaches_and_presses_the_buttons(popup, aloud):
    popup.show_state(translated())
    assert popup.read_selected.focusPolicy() & Qt.FocusPolicy.TabFocus
    QTest.keyClick(popup.read_selected, Qt.Key.Key_Space)
    assert aloud.reader.read_texts == [("look this up", "en", False)]


@pytest.mark.parametrize(("state", "shown"), [
    (LookupState(1, TRANSLATING, "look this up"), (False, False)),
    (LookupState(1, PRIVATE, "look this up"), (False, False)),
    (translated(), (True, True)),
    (LookupState(1, NOT_TRANSLATED, "look this up", language="en"), (True, False)),
    (LookupState(1, ALREADY_YOURS, "查一下", into="zh-Hans", language="zh-Hans"), (True, False)),
    (translated(text="2026", language=""), (False, True)),
], ids=lambda value: getattr(value, "kind", ""))
def test_a_button_shows_with_the_outcome_beside_a_text_whose_language_is_known(popup, state, shown):
    popup.show_state(state)
    assert (not popup.read_selected.isHidden(), not popup.read_translation.isHidden()) == shown
    assert popup.slow.isHidden() is not any(shown)


def test_with_no_voice_the_button_is_gray_and_says_where_to_add_one_until_it_is_added(popup, aloud):
    popup.show_state(translated(text="東京に行きます", language="ja"))
    assert not popup.read_selected.isEnabled() and popup.read_translation.isEnabled()
    reason = popup.read_selected.toolTip()
    assert "no Japanese voice" in reason and "Time & language" in reason
    assert popup.read_selected.accessibleDescription() == reason
    aloud.reader.installed.append(Voice("haruka", "Haruka", "ja-JP"))
    aloud.look_for_voices()
    assert popup.read_selected.isEnabled() and popup.read_selected.toolTip() == "Read the selected text aloud"
    assert popup.read_selected.accessibleDescription() == ""


def test_gray_and_reading_differ_from_ready_in_shape_not_only_in_color(popup, aloud):
    """H5: each state is another drawing."""
    popup.show_state(translated())
    button, seen = popup.read_selected, []
    popup.show()
    seen.append(button.shape_shown())
    click(button)
    seen.append(button.shape_shown())
    popup.show_state(translated(number=2, text="こんにちは", language="ja"))
    seen.append(button.shape_shown())
    assert len(set(seen)) == 3
    assert not button.grab().toImage().isNull()


def test_closing_the_popup_or_another_state_stops_its_reading_but_not_the_history_s(popup, history, aloud):
    popup.show_state(translated())
    popup.show()
    click(popup.read_selected)
    popup.close()
    assert aloud.reader.key is None
    popup.show_state(translated())
    click(popup.read_selected)
    popup.show_state(LookupState(1, TRANSLATING, "look this up"))  # another language was picked
    assert aloud.reader.key is None
    history.open([entry()])
    popup.show_state(translated())
    popup.show()
    click(history.entries[0].read_text)
    popup.close()
    assert aloud.reader.key is not None


def test_each_lookup_of_the_history_has_both_buttons(history, aloud):
    history.open([entry(2, "second", "第二"), entry(1, "first", "第一")])
    click(history.entries[1].read_text)
    click(history.entries[0].read_translation)
    assert aloud.reader.read_texts == [("first", "en", False), ("第二", "zh-Hans", False)]


def test_closing_or_clearing_the_history_stops_its_reading(history, aloud):
    for leave in (history.close, lambda: click(history.clear)):
        history.open([entry()])
        click(history.entries[0].read_text)
        leave()
        assert aloud.reader.key is None


def test_a_list_built_again_still_shows_what_is_being_read(history, aloud):
    history.open([entry(1)])
    click(history.entries[0].read_text)
    history.show_lookups([entry(2, "second", "第二"), entry(1)])
    assert history.entries[1].read_text.accessibleName() == "Stop reading"
    assert history.entries[0].read_text.accessibleName() == "Read the selected text aloud"


def test_slow_is_one_setting_for_both_windows(popup, history, aloud):
    asked = []
    aloud.slowly_asked.connect(asked.append)
    popup.show_state(translated())
    history.open([entry()])
    click(popup.slow)
    assert asked == [True]
    aloud.set_slowly(True)  # the setting is kept, and comes back
    assert popup.slow.isChecked() and history.slow.isChecked() and asked == [True]
    click(popup.read_selected)
    assert aloud.reader.read_texts == [("look this up", "en", True)]


def test_a_reading_that_fails_is_told_in_words(aloud):
    told = []
    aloud.failed.connect(told.append)
    aloud.reader.fail()
    assert told == ["Could not read it aloud."]


def test_quitting_lets_go_of_the_output(aloud):
    aloud.close()
    assert aloud.reader.closed


def test_until_it_is_heard_the_button_waits_and_a_click_cancels(aloud, popup):
    """Josh, 2027-01-02: nothing said that the sound was on its way."""
    popup.show_state(translated())
    button = popup.read_selected
    aloud.reader.silent = True
    button.click()
    assert button.shape_shown() == "wait" and "ready" in button.accessibleName() == button.toolTip() and button._dots.isActive()
    before = button._dot
    button._dots.timeout.emit()
    assert button._dot != before and popup.read_translation.shape_shown() == "speaker"
    aloud.reader.silent = False
    aloud.reading_changed.emit()  # the first sound
    assert button.shape_shown() == "stop" and button.accessibleName() == "Stop reading" and not button._dots.isActive()
    button.click()
    aloud.reader.silent = True
    button.click()
    button.click()
    assert button.shape_shown() == "speaker" and aloud.reader.key is None


def test_the_voice_is_made_ready_when_the_mouse_or_the_keyboard_reaches_the_button(qapp):
    natural = Natural()
    aloud = ReadAloud(None, slowly=False, make_reader=FakeReader, natural=natural)
    popup = LookupPopup(copy=lambda text: None, aloud=aloud)
    popup.show_state(translated())
    assert natural.near == []
    place = QPointF(3, 3)
    qapp.sendEvent(popup.read_selected, QEnterEvent(place, place, place))
    qapp.sendEvent(popup.read_selected, QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason))
    qapp.sendEvent(popup.read_selected, QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.ActiveWindowFocusReason))
    assert natural.near == [("look this up", "en")] * 2
    popup.close()
