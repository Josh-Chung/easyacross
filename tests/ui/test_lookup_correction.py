"""Edit in the lookup popup: correcting what was misread on the screen (docs/screen-lookup.md F6)."""

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

import pytest

from realtime_subtitles.app.lookups import (ALREADY_YOURS, NO_TEXT, NOT_TRANSLATED, PAUSED, PRIVATE, SCREEN_FAILED,
                                            TRANSLATED, TRANSLATING, LookupState)
from tests.ui.test_lookup_popup import buttons_shown, click, popup  # noqa: F401 (a fixture)

READ = LookupState(3, TRANSLATED, "rnodern life", "现代生活", "zh-Hans", "translate_into", from_screen=True)


@pytest.fixture
def corrected(popup):  # noqa: F811
    asked = []
    popup.corrected.connect(lambda number, text: asked.append((number, text)))
    return asked


@pytest.mark.parametrize("kind, offered", [(TRANSLATED, True), (NOT_TRANSLATED, True), (ALREADY_YOURS, True),
                                           (TRANSLATING, False), (PAUSED, False), (PRIVATE, False)])
def test_edit_is_offered_once_a_screen_lookup_has_its_outcome(popup, kind, offered):  # noqa: F811
    popup.show_state(LookupState(1, kind, "text", into="en", from_screen=True))
    assert ("Edit" in buttons_shown(popup)) is offered
    popup.show_state(LookupState(1, kind, "text", into="en"))
    assert "Edit" not in buttons_shown(popup)  # selected text has no reading mistakes


def test_editing_shows_the_whole_text_and_translate_sends_the_corrected_one(popup, corrected):  # noqa: F811
    popup.show_state(READ)
    click(popup, "Edit")
    assert popup.editor.toPlainText() == "rnodern life" and not popup.editor.isHidden() and popup.selected.isHidden()
    assert buttons_shown(popup) == ["Translate", "Back"]
    popup.editor.setPlainText("  modern life\n")
    click(popup, "Translate")
    assert corrected == [(3, "modern life")]
    popup.show_state(LookupState(4, TRANSLATING, "modern life", from_screen=True))
    assert popup.editor.isHidden() and not popup.selected.isHidden() and not popup.editing


def test_the_keyboard_is_enough(popup, corrected):  # noqa: F811
    popup.show_state(READ)
    popup.show()
    popup.edit()
    popup.editor.setPlainText("modern life")
    QTest.keyClick(popup.editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    assert corrected == [(3, "modern life")]
    QTest.keyClick(popup.editor, Qt.Key.Key_Escape)  # back to the lookup, not out of the popup
    assert popup.isVisible() and not popup.editing and "rnodern life" in popup.selected.text()
    assert popup.translation.text() == "现代生活" and not popup.translation.isHidden()
    QTest.keyClick(popup, Qt.Key.Key_Escape)
    assert not popup.isVisible()


def test_an_empty_text_cannot_be_sent(popup, corrected):  # noqa: F811
    popup.show_state(READ)
    popup.edit()
    popup.editor.setPlainText("  \n")
    [translate] = [button for button in popup.buttons() if button.text() == "Translate"]
    assert not translate.isEnabled()
    QTest.keyClick(popup.editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    assert corrected == []


def test_no_text_and_a_failed_reading_are_said(popup):  # noqa: F811
    popup.show_state(LookupState(1, NO_TEXT, from_screen=True))
    assert "No text was found there" in popup.message.text() and buttons_shown(popup) == []
    popup.show_state(LookupState(1, SCREEN_FAILED, message="no room", from_screen=True))
    assert "no room" in popup.message.text()
