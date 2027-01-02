"""What a screen reader is told: each control's name and what it is for, new messages, and the lines (ui/spoken.py)."""

import pytest
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import QCheckBox, QPushButton, QWidget

from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui import spoken
from realtime_subtitles.ui.offer_bar import OfferBar
from realtime_subtitles.ui.settings_parts import HelpText, Page, WarningText
from realtime_subtitles.ui.spoken import Announcer
from realtime_subtitles.ui.subtitle_model import FINAL_ROW, NONE_STATE, TRANSLATED_STATE, Row
from tests.ui.test_usability import settings_pages, subtitles


def heard(control) -> tuple[str, str]:
    interface = QAccessible.queryAccessibleInterface(control)
    return interface.text(QAccessible.Text.Name), interface.text(QAccessible.Text.Description)


@pytest.fixture
def told(monkeypatch):
    words = []
    monkeypatch.setattr(spoken, "_tell", lambda widget, message: words.append(message))
    return words


def test_every_button_of_the_subtitle_window_says_what_it_is_for(qapp):
    for _, window in subtitles(qapp):
        row = window.controls
        for button in (row.start_button, row.stop_button, *row.source_buttons.values(), row.language_button, row.presets_button,
                       row.lighter_button):
            name, purpose = heard(button)
            assert name and purpose and purpose != name
        assert heard(row.presets_button)[0] == "Presets"  # no arrow
        assert heard(row.source_buttons[PC_AUDIO])[1] == "Subtitles for what this PC plays"
    window.close()


def test_settings_say_what_each_control_is_for(qapp):
    pages = {}
    for title, window in settings_pages(qapp):
        pages[title] = window.pages[window.page_list.currentRow()]
    look, sources, general = pages["Subtitles"], pages["Sources"], pages["General"]
    assert heard(look.original_color_button) == ("Color: #F6E9D9", "Original line")
    assert heard(look.translation_color_reset) == ("Theme color", "Translation line")
    assert heard(look.size_box)[1].startswith("The size of the original line")
    assert heard(sources.one_sentence_box)[1].startswith("Each line holds one sentence")
    assert heard(general.hotkey_edits["lookup"])[0] == "Look up the selection: translate the text you selected. Hotkey: Ctrl+Alt+T"
    general.hotkey_edits["lookup"].clear()
    assert heard(general.hotkey_edits["lookup"])[0] == "Look up the selection: translate the text you selected. Hotkey: none"
    assert "asks first" in heard(look.restore_button)[1]
    unclear = [look.font_box, look.opacity_slider, sources.device_box, sources.channel_box, *general.hotkey_edits.values(),
               general.copy_box, general.tell_pushed_out_box, general.read_slowly_box,
               general.natural_voice_box, general.voice_download_button, general.voice_delete_button]  # by ear, Josh, 2026-12-31
    assert [heard(one)[0] for one in unclear if not heard(one)[1] or not one.toolTip()] == []
    assert heard(look.opacity_slider)[0] == "Background: how solid it is, in percent"
    for typed in (look.font_box, pages["Languages"].choices["translate_into"], pages["Languages"].choices["second"],
                  *general.hotkey_edits.values()):
        assert heard(typed)[0] and heard(typed.lineEdit()) == heard(typed)  # Narrator goes to the field inside
    assert all("press the keys" in heard(edit)[1] for edit in general.hotkey_edits.values())
    window.close()


def test_help_belongs_to_the_control_above_it_and_follows_its_changes(qapp):
    page, first, second = Page(), QCheckBox("first"), QPushButton("second")
    note, warning, other = HelpText("One."), WarningText(), HelpText("About the group.")
    page.full_row(first)
    page.full_row(note)
    page.full_row(warning)
    page.row("Label", second)
    page.group("Another")
    page.full_row(other)
    assert heard(first)[1] == "One." and heard(second)[1] == "Label"  # the next group's help is not its own
    warning.say(["it is late"])
    note.say("Two.")
    assert heard(first)[1] == "Two. Warning: it is late"
    note.say("")
    warning.say([])
    assert heard(first)[1] == ""


def test_a_message_is_announced_once_while_its_numbers_count(qapp, told):
    widget = QWidget()
    announcer = Announcer(widget)
    announcer.say(["Checking"])
    assert told == []  # nobody is told of what is not on the screen
    widget.show()
    for message in ("Downloading", "1 MB of 9 MB", "2 MB of 9 MB", "9 MB of 9 MB", "", "Done", "Done"):
        announcer.say([message])
    assert told == ["Downloading", "1 MB of 9 MB", "Done"]
    widget.close()


def test_warnings_and_live_help_are_announced_and_other_help_is_not(qapp, told):
    page = Page()
    still, live, warning = HelpText(), HelpText(live=True), WarningText()
    for text in (still, live, warning):
        page.full_row(text)
    page.show()
    still.say("quiet")
    live.say("Unpacking ...")
    warning.say(["no room"])
    assert told == ["Unpacking ...", "Warning: no room"]
    page.close()


def test_a_question_is_announced_each_time_it_comes(qapp, told):
    window = QWidget()
    bar = OfferBar(window)
    window.show()
    bar.ask("Switch to French?")
    bar.withdraw()
    bar.ask("Switch to French?")
    assert told == ["Switch to French?"] * 2
    window.close()


def test_the_lines_can_be_read_but_are_never_announced(qapp, told, monkeypatch):
    for _, window in subtitles(qapp):
        pass
    rows = [Row(PC_AUDIO, "Good morning.", "早上好。", FINAL_ROW, TRANSLATED_STATE, 1),
            Row(MICROPHONE, "Hello", "", "partial", NONE_STATE, 0)]
    monkeypatch.setattr(window.model, "rows", lambda: rows)
    monkeypatch.setattr(window.model, "messages", lambda: ["Translation paused"])
    monkeypatch.setattr(window, "_row_targets", lambda: {})
    told.clear()
    window.refresh()
    window.refresh()
    assert heard(window._text)[0] == "PC: Good morning. 早上好。\nMic: Hello"
    assert told == ["Translation paused"]
    window.close()
