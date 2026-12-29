"""F4: the lookup popup (#7): what each state shows, the choices it sends, where it opens."""

import ctypes
from ctypes import wintypes

import pytest
import shiboken6
from PySide6.QtCore import QByteArray, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QFontMetrics, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from realtime_subtitles.app.lookups import (ALREADY_YOURS, ASK_COPY, CANCEL, COPY_ALWAYS, COPY_NO, COPY_YES, COPYING,
                                            HIDE, NO_TRANSLATOR, NOT_TRANSLATED, NOTHING_SELECTED, PAUSED, PRIVATE,
                                            READING, SEND, TOO_LONG, TRANSLATE_ANYWAY, TRANSLATED, TRANSLATING,
                                            UNREADABLE, CopyNotes, LookupState)
from realtime_subtitles.lookup.clipboard_history import DELETED, FAILED, HISTORY_OFF, NOT_FOUND, REFUSED
from realtime_subtitles.lookup.privacy import find_private
from realtime_subtitles.ui import lookup_popup, theme
from realtime_subtitles.ui.lookup_popup import LookupPopup, popup_place
from realtime_subtitles.ui.settings_parts import measure

CARD = "4111 1111 1111 1111"


@pytest.fixture
def popup(qapp):
    copied, given_back, chosen, switch, quiet = [], [], [], [], []
    made = LookupPopup(copy=copied.append, give_back=lambda: given_back.append(True))
    made.chosen.connect(lambda number, choice: chosen.append((number, choice)))
    made.switch_asked.connect(lambda: switch.append(True))
    made.quiet_asked.connect(lambda: quiet.append(True))
    made.copied, made.given_back, made.choices, made.switch = copied, given_back, chosen, switch
    made.quiet = quiet
    yield made
    made.close()
    made.deleteLater()


def buttons_shown(popup) -> list[str]:
    return [button.text() for button in popup.buttons() if not button.isHidden()]


def click(popup, label: str) -> None:
    [button] = [b for b in popup.buttons() if b.text() == label and not b.isHidden()]
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def test_while_reading_and_translating_the_translation_waits_and_nothing_is_asked(popup):
    popup.show_state(LookupState(1, READING))
    assert popup.translation.text() == "..." and buttons_shown(popup) == []

    popup.show_state(LookupState(1, TRANSLATING, "look this up"))
    assert "look this up" in popup.selected.text() and popup.translation.text() == "..."
    assert buttons_shown(popup) == []


def test_a_translation_is_shown_with_copy_which_copies_it(popup):
    popup.show_state(LookupState(1, TRANSLATED, "look this up", "查一下"))

    assert popup.translation.text() == "查一下" and buttons_shown(popup) == ["Copy"]
    click(popup, "Copy")
    assert popup.copied == ["查一下"]


def test_a_text_already_in_your_language_says_which(popup):
    """Issue #2, PRD F8."""
    popup.show_state(LookupState(1, ALREADY_YOURS, "bonjour", into="fr"))
    assert "This text is already in French." in popup.message.text() and not popup.message.isHidden()
    assert popup.translation.isHidden() and buttons_shown(popup) == []


def test_a_hidden_part_the_translation_lost_is_shown_after_it(popup):
    popup.show_state(LookupState(1, TRANSLATED, f"card {CARD}", "卡", lost=(CARD,)))
    assert CARD in popup.message.text() and not popup.message.isHidden()


def test_private_text_is_marked_named_and_asked_about(popup):
    text = f"My card is {CARD}, thanks"
    popup.show_state(LookupState(3, PRIVATE, text, private=tuple(find_private(text))))

    assert f"<b><u>{CARD}</u></b>" in popup.selected.text()  # marked by weight and line, never color alone (H5)
    assert "private data" in popup.message.text() and "a card number" in popup.message.text()
    assert buttons_shown(popup) == ["Hide them and send the rest", "Send anyway", "Cancel"]
    assert popup.translation.isHidden()


@pytest.mark.parametrize("label, choice", [("Hide them and send the rest", HIDE), ("Send anyway", SEND)])
def test_each_privacy_choice_is_sent_for_the_lookup_it_answers(popup, label, choice):
    text = f"card {CARD}"
    popup.show_state(LookupState(3, PRIVATE, text, private=tuple(find_private(text))))
    popup.show_state(LookupState(4, PRIVATE, text, private=tuple(find_private(text))))

    click(popup, label)

    assert popup.choices == [(4, choice)]


def test_cancel_and_esc_close_the_popup_and_give_the_keyboard_back(popup):
    text = f"card {CARD}"
    popup.show_state(LookupState(5, PRIVATE, text, private=tuple(find_private(text))))
    click(popup, "Cancel")
    assert popup.choices == [(5, CANCEL)] and popup.given_back == [True]

    popup.show_state(LookupState(6, TRANSLATED, "look this up", "查一下"))
    QTest.keyClick(popup, Qt.Key.Key_Escape)
    assert popup.given_back == [True, True] and popup.isHidden()


def test_an_over_long_selection_gives_its_count_and_offers_translate_anyway(popup):
    popup.show_state(LookupState(7, TOO_LONG, "x" * 2_001))

    assert "2,001" in popup.message.text() and "$" not in popup.message.text()
    assert buttons_shown(popup) == ["Translate anyway", "Cancel"]
    click(popup, "Translate anyway")
    assert popup.choices == [(7, TRANSLATE_ANYWAY)]


def test_a_paid_translator_s_ask_names_its_estimated_cost_or_that_none_is_known(popup):
    popup.show_state(LookupState(8, TOO_LONG, "x" * 2_001, paid=True, cost=0.01234))
    assert "$0.0123" in popup.message.text()

    popup.show_state(LookupState(9, TOO_LONG, "x" * 2_001, paid=True, cost=None))
    assert "no price is known" in popup.message.text()


def test_while_paused_the_popup_offers_the_switch_window(popup):
    popup.show_state(LookupState(10, PAUSED, "look this up"))

    assert "paused" in popup.message.text() and buttons_shown(popup) == ["Switch translator..."]
    click(popup, "Switch translator...")
    assert popup.switch == [True]


@pytest.mark.parametrize("state, words", [
    (LookupState(11, NOTHING_SELECTED), "No selected text was found"),  # VS Code hides its selection (2026-12-19)
    (LookupState(11, UNREADABLE), "Could not read the selected text"),
    (LookupState(11, NOT_TRANSLATED, "look this up"), "Could not translate"),
    (LookupState(11, NO_TRANSLATOR, "look this up", message="No key for Microsoft Translator."), "No key"),
])
def test_each_dead_end_says_what_happened_in_words(popup, state, words):
    popup.show_state(state)
    no_selection = state.kind in (NOTHING_SELECTED, UNREADABLE)  # read it from the screen instead (Josh, 2026-12-29)
    assert words in popup.message.text() and buttons_shown(popup) == (["Read it from the screen"] if no_selection else [])


@pytest.mark.parametrize("kind", [ASK_COPY, NOTHING_SELECTED, UNREADABLE])
def test_read_it_from_the_screen_asks_for_the_box(popup, kind):
    asked = []
    popup.screen_asked.connect(lambda: asked.append(True))
    popup.show_state(LookupState(4, kind))
    click(popup, "Read it from the screen")
    assert asked == [True] and popup.choices == []


def test_after_a_longer_message_the_popup_is_as_small_as_a_new_one(popup):
    short = LookupState(1, NOTHING_SELECTED)
    popup.show_state(short)
    size = popup.size()
    popup.show_state(LookupState(2, ASK_COPY, history_on=True, cloud_sync_on=True))
    assert popup.height() > size.height()
    popup.show_state(short)
    assert popup.size() == size


def test_a_long_text_and_a_long_translation_are_whole_and_scroll(popup):
    """Josh, 2026-12-29: the hidden part of a long text may hold the mistake to correct."""
    text, translation = ("\n".join(f"{word} {n}" for n in range(1, 61)) for word in ("line", "行"))
    popup.show_state(LookupState(1, TRANSLATED, text, translation, "zh-Hans"))
    for shown, last, lines in ((popup.selected, "line 60", 6), (popup.translation, "行 60", 10)):
        assert last in shown.text() and shown.scrolls()
        assert shown.height() <= QFontMetrics(shown.label.font()).lineSpacing() * lines < shown.label.height()
        bar = shown.verticalScrollBar()
        popup.show()
        QTest.qWait(1)
        assert bar.maximum() == shown.label.height() - shown.viewport().height()  # to the very last line
        bar.setValue(bar.maximum())
    popup.show_state(LookupState(2, TRANSLATED, "short", "短", "zh-Hans"))
    assert not popup.selected.scrolls() and popup.selected.height() == popup.selected.label.height()
    popup.show_state(LookupState(3, TRANSLATED, text, translation, "zh-Hans"))
    assert popup.selected.verticalScrollBar().value() == 0  # the next text from its start


def test_a_private_part_far_down_is_marked_too(popup):
    text = "word\n" * 30 + CARD
    popup.show_state(LookupState(1, PRIVATE, text, private=tuple(find_private(text))))
    assert f"<b><u>{CARD}</u></b>" in popup.selected.text()


def test_a_whole_book_selected_is_shown_in_part(popup):
    popup.show_state(LookupState(1, TOO_LONG, "word " * 200_000))
    assert popup.selected.text().endswith("…") and len(popup.selected.text()) < 21_000


@pytest.mark.parametrize("box, expected", [
    ((100, 100, 300, 200), (100, 312)),  # below the box
    ((100, 500, 300, 250), (100, 188)),  # near the bottom, as a picture in a chat: above it, not over it
    ((100, 50, 300, 700), (412, 50)),  # tall: right of it
    ((600, 50, 390, 700), (188, 50)),  # tall and at the right: left of it
    ((50, 20, 900, 700), (50, 500)),  # nearly the whole screen: over as little of it as can be
])
def test_the_popup_sits_beside_the_box_drawn_on_the_screen(box, expected):
    corner = (box[0] + box[2], box[1] + box[3])  # the pointer, as the drag ends
    assert popup_place(corner, (400, 300), (0, 0, 1000, 800), 12, box) == expected


@pytest.mark.parametrize("pointer, size, expected", [
    ((100, 100), (200, 100), (112, 112)),  # below and right of the pointer
    ((950, 100), (200, 100), (738, 112)),  # no room on the right: left of it
    ((100, 750), (200, 100), (112, 638)),  # no room below: above it
    ((500, 400), (1200, 900), (0, 0)),  # bigger than the screen: its top left corner
])
def test_the_popup_opens_by_the_pointer_and_inside_the_work_area(pointer, size, expected):
    assert popup_place(pointer, size, (0, 0, 1000, 800), 12) == expected


@pytest.mark.parametrize("box", [(0, 0, 500, 650), (100, 100, 300, 200), (100, 500, 300, 250), (600, 50, 390, 700)])
def test_the_popup_stays_on_its_side_of_the_box_as_the_translation_comes_in(box):
    """Josh, 2026-12-29: a box over most of the left half; the popup opened below it, then went to its right."""
    small, full = (popup_place((0, 0), (400, height), (0, 0, 1000, 800), 12, box, grows_to=380) for height in (90, 380))
    if box[1] == 500:  # above the box: its lower edge stays
        assert small[0] == full[0] and small[1] + 90 == full[1] + 380 == 488
    else:
        assert small == full
    if box[3] == 650:
        assert small == (512, 0)  # right of it from the start


def test_a_selection_s_popup_stays_on_its_side_of_the_pointer_too():
    small, full = (popup_place((300, 500), (400, height), (0, 0, 1000, 800), 12, grows_to=380) for height in (90, 380))
    assert small[1] + 90 == full[1] + 380 == 488
    assert popup_place((300, 350), (400, 90), (0, 0, 1000, 700), 12, grows_to=380) == (312, 362)  # room on neither side


def test_the_room_kept_is_the_full_popup_s_height(popup):
    long = "word " * 1000
    popup.show_state(LookupState(1, TRANSLATED, long, long, "en", "second"))
    assert abs(popup._tallest() - popup.height()) <= 12


def test_without_a_selection_the_screen_hotkey_is_told_as_it_is_set(qapp):
    """Josh, 2026-12-29: the program probably does not share its selected text."""
    made = LookupPopup(screen_hotkey=lambda: "Ctrl+Alt+J")
    for kind in (NOTHING_SELECTED, UNREADABLE):
        made.show_state(LookupState(1, kind))
        assert "Ctrl+Alt+J" in made.message.text() and "draw a box" in made.message.text()
    made.show_state(LookupState(1, PAUSED, "text"))
    assert "Ctrl+Alt+J" not in made.message.text()
    made.deleteLater()


def test_the_popup_shows_at_once_but_takes_the_keyboard_only_when_told(popup, qapp):
    """The selection is read from the program that has the keyboard: a popup that took it while the reading was under
    way was read in its place (Josh, 2026-12-19: python.exe read instead of Chrome and Typora)."""
    popup.open_at(QPoint(200, 200))
    qapp.processEvents()
    assert popup.isVisible() and not popup.isActiveWindow()

    popup.take_keyboard()
    assert QTest.qWaitForWindowActive(popup, 1000)


# --- reading by copying (F1) ---------------------------------------------------------------------------------

def test_the_copy_offer_says_what_copying_does(popup, qapp):
    popup.open_at(QPoint(200, 200))
    popup.show_state(LookupState(4, ASK_COPY, history_on=True, cloud_sync_on=False))

    assert buttons_shown(popup) == ["Read it by copying", "Read it from the screen", "Always read it by copying", "Don't copy"]
    assert "the clipboard is not used" in popup.message.text()
    words = popup.message.text()
    assert "on the clipboard for a moment" in words and "removed from clipboard history" in words
    assert "oldest unpinned entry" in words and "other devices" not in words


def answer_to_a_click(popup) -> tuple:
    """The popup's answer when Windows asks whether a click on it may take the keyboard; Qt passes the message
    as a VoidPtr."""
    message = wintypes.MSG(message=lookup_popup.WM_MOUSEACTIVATE)
    return popup.nativeEvent(QByteArray(b"windows_generic_MSG"), shiboken6.VoidPtr(ctypes.addressof(message)))


def test_until_the_popup_is_given_the_keyboard_a_click_on_it_does_not_take_it(popup, qapp):
    """In WeChat a copy after a click on the offer's yes that took the keyboard copied nothing (Josh,
    2026-12-19). The values are WinUser.h's, Windows SDK 10.0.26100.0."""
    assert (lookup_popup.WM_MOUSEACTIVATE, lookup_popup.MA_NOACTIVATE) == (0x0021, 3)
    popup.open_at(QPoint(200, 200))
    popup.show_state(LookupState(4, ASK_COPY, history_on=True))
    assert answer_to_a_click(popup) == (True, lookup_popup.MA_NOACTIVATE)

    popup.take_keyboard()
    assert answer_to_a_click(popup)[0] is False  # Qt's own answer, which lets the click take the keyboard
    popup.open_at(QPoint(200, 200))  # the next lookup
    assert answer_to_a_click(popup) == (True, lookup_popup.MA_NOACTIVATE)


def extended_style(popup) -> int:
    return ctypes.WinDLL("user32").GetWindowLongW(int(popup.winId()), lookup_popup.foreground.GWL_EXSTYLE)


def test_until_the_popup_is_given_the_keyboard_a_click_on_it_leaves_the_program_in_front(popup, qapp):
    """Refusing the keyboard was not enough: a click on the offer still took the front from WeChat, and no
    window had it as the copy began, which then would not send Ctrl+C (Josh's try, watched, 2026-12-19).
    WS_EX_NOACTIVATE: a window with it "does not become the foreground window when the user clicks it"
    (learn.microsoft.com, Extended Window Styles, updated 2025-07-16)."""
    no_activate = lookup_popup.foreground.WS_EX_NOACTIVATE
    popup.open_at(QPoint(200, 200))
    popup.show_state(LookupState(4, ASK_COPY, history_on=True))
    qapp.processEvents()
    assert extended_style(popup) & no_activate  # on the real window, as shown

    popup.take_keyboard()
    assert not extended_style(popup) & no_activate and QTest.qWaitForWindowActive(popup, 1000)
    popup.close()
    popup.open_at(QPoint(200, 200))  # the next lookup
    assert extended_style(popup) & no_activate


def test_off_windows_no_window_style_is_set(popup, monkeypatch):
    """Offscreen, a window's id is not a Windows window: setting a style there could reach another program's."""
    styled = []
    monkeypatch.setattr(lookup_popup.QGuiApplication, "platformName", staticmethod(lambda: "offscreen"))
    monkeypatch.setattr(lookup_popup.foreground, "keep_out_of_front", lambda window, on: styled.append(on))
    popup.open_at(QPoint(200, 200))
    popup.take_keyboard()
    assert styled == []


@pytest.mark.parametrize("history_on, cloud_sync_on, said, unsaid", [
    (True, True, ["removed from clipboard history", "other devices"], []),
    (False, False, ["on the clipboard for a moment"], ["clipboard history", "other devices"]),
])
def test_the_offer_says_only_what_windows_settings_make_true(popup, history_on, cloud_sync_on, said, unsaid):
    popup.show_state(LookupState(4, ASK_COPY, history_on=history_on, cloud_sync_on=cloud_sync_on))
    words = popup.message.text()
    assert all(part in words for part in said) and not any(part in words for part in unsaid)


@pytest.mark.parametrize("label, choice", [("Read it by copying", COPY_YES),
                                           ("Always read it by copying", COPY_ALWAYS)])
def test_yes_sends_its_answer_and_the_popup_stays_open_while_the_program_copies(popup, qapp, label, choice):
    """The program never lost the keyboard, so there is none to give back."""
    popup.open_at(QPoint(200, 200))
    popup.show_state(LookupState(4, ASK_COPY, history_on=True))
    click(popup, label)
    qapp.processEvents()
    assert popup.choices == [(4, choice)] and popup.given_back == [] and popup.isVisible()


def test_a_withdrawn_offer_closes_and_cancels_its_lookup_and_leaves_the_keyboard_where_it_went(popup, qapp):
    popup.open_at(QPoint(200, 200))
    popup.show_state(LookupState(4, ASK_COPY, history_on=True))
    qapp.processEvents()
    assert popup.covers(popup.geometry().center()) and not popup.covers(popup.geometry().bottomRight() + QPoint(9, 9))

    popup.withdraw()
    assert popup.choices == [(4, CANCEL)] and not popup.isVisible() and popup.given_back == []
    assert not popup.covers(popup.geometry().center())


def test_don_t_copy_sends_its_answer(popup):
    popup.show_state(LookupState(4, ASK_COPY, history_on=True))
    click(popup, "Don't copy")
    assert popup.choices == [(4, COPY_NO)]


def test_while_copying_the_translation_waits_and_nothing_is_asked(popup):
    popup.show_state(LookupState(4, COPYING))
    assert popup.translation.text() == "..." and buttons_shown(popup) == []


def test_a_copy_that_pushed_out_an_entry_says_so_until_told_not_to(popup):
    popup.show_state(LookupState(4, TRANSLATED, "copied", "复制的", copy=CopyNotes(DELETED, pushed_out=True)))
    assert "oldest unpinned clipboard history entry was pushed out" in popup.notes.text()
    assert buttons_shown(popup) == ["Copy", "Don't tell me again"]

    click(popup, "Don't tell me again")
    assert popup.quiet == [True]
    assert buttons_shown(popup) == ["Copy"] and popup.notes.isHidden()


@pytest.mark.parametrize("notes, said", [
    (CopyNotes(NOT_FOUND), []),  # Windows kept no copy: the put-back came first (Josh's Telegram try, 2026-12-19)
    (CopyNotes(REFUSED), ["stayed in clipboard history"]),
    (CopyNotes(FAILED, put_back=False), ["stayed in clipboard history", "could not be put back"]),
    (CopyNotes(DELETED), []),
    (CopyNotes(HISTORY_OFF), []),
])
def test_what_a_copy_left_behind_is_said_after_the_lookup_s_own_message(popup, notes, said):
    popup.show_state(LookupState(4, UNREADABLE, copy=notes))
    assert "Could not read the selected text" in popup.message.text()
    assert all(part in popup.notes.text() for part in said) and popup.notes.isHidden() == (not said)


def test_a_copy_s_notes_read_as_a_warning_a_section_apart_from_the_translation(popup, qapp):
    """Josh, 2026-12-19: a note read as part of the translation, then as the selected text. A different set looks
    different (G2) without a fourth hue (C3): the warnings' own bold lead, in a box of the controls' surface, and
    more space around it than inside the rest (H2)."""
    popup.open_at(QPoint(200, 200))
    popup.show_state(LookupState(4, TRANSLATED, "copied", "复制的", copy=CopyNotes(FAILED)))
    qapp.processEvents()

    assert "<b>Warning:</b>" in popup.notes.text()
    assert "stayed in clipboard history" not in popup.translation.text() + popup.message.text()
    box = popup.notes.parentWidget()
    top = box.mapTo(popup, QPoint(0, 0)).y()
    assert top - (popup.translation.y() + popup.translation.height()) >= theme.layout()["space_settings_section"]
    picture = popup.grab().toImage()

    def color_at(point: QPoint) -> str:  # the picture is in device pixels: Windows' display scaling
        ratio = picture.devicePixelRatio()
        return picture.pixelColor(round(point.x() * ratio), round(point.y() * ratio)).name()

    inside = box.mapTo(popup, QPoint(box.width() // 2, 1))  # the box's top inset, above its text
    ground = QPoint(popup.width() // 2, theme.layout()["space_settings_padding"] // 2)  # the popup's own ground
    assert color_at(inside) == theme.settings_colors()["surface_control"].lower()
    assert color_at(ground) == theme.settings_colors()["surface_settings"].lower()


# --- the language list (issue #2, PRD F8) ---------------------------------------------------------

def picks(popup):
    made = []
    popup.language_chosen.connect(lambda number, code: made.append((number, code)))
    return made


def test_the_list_shows_the_language_and_another_choice_is_sent(popup):
    made = picks(popup)
    popup.show_state(LookupState(7, TRANSLATED, "look this up", "查一下", into="zh-Hans", chooses="translate_into"))
    assert not popup.language.isHidden() and popup.language.currentText() == "Chinese Simplified"
    popup.language.activated.emit(popup.language.findData("zh-Hans"))  # the same: nothing to do
    popup.language.activated.emit(popup.language.findData("ja"))
    assert made == [(7, "ja")]
    popup.show_state(LookupState(7, TRANSLATING, "look this up", into="ja", chooses="translate_into"))
    assert popup.language.currentText() == "Japanese" and popup.translation.text() == "..."


@pytest.mark.parametrize("kind", [READING, ASK_COPY, COPYING, PRIVATE, TOO_LONG, PAUSED, NO_TRANSLATOR])
def test_the_list_is_hidden_until_there_is_a_text_to_translate_again(popup, kind):
    popup.show_state(LookupState(1, kind, "text"))
    assert popup.language.isHidden()


def test_a_text_already_yours_offers_a_second_language_other_than_yours(popup):
    made = picks(popup)
    popup.show_state(LookupState(3, ALREADY_YOURS, "bonjour", into="fr", chooses="second"))
    assert popup.language.currentText() == "" and "second language" in popup.language.lineEdit().placeholderText()
    line = popup.language.lineEdit()
    popup.adjustSize()
    popup.layout().activate()
    assert popup.language.width() >= popup.language.sizeHint().width()
    assert line.fontMetrics().horizontalAdvance(line.placeholderText()) < popup.language.sizeHint().width() - 40  # its arrow
    popup.language.activated.emit(popup.language.findData("fr-CA"))  # French too
    assert made == [] and popup.language.currentText() == ""
    popup.language.activated.emit(popup.language.findData("en"))
    assert made == [(3, "en")]


def test_opening_the_list_does_not_close_the_popup_but_a_click_elsewhere_does(popup, qapp, monkeypatch):
    popup.show_state(LookupState(1, TRANSLATED, "text", "译文", into="zh-Hans", chooses="translate_into"))
    popup.show()
    popup._was_active = True
    monkeypatch.setattr(popup, "isActiveWindow", lambda: False)
    monkeypatch.setattr(popup, "_own_list_open", lambda: True)
    popup.changeEvent(QEvent(QEvent.Type.ActivationChange))
    assert popup.isVisible()
    monkeypatch.setattr(popup, "_own_list_open", lambda: False)
    popup.changeEvent(QEvent(QEvent.Type.ActivationChange))
    assert not popup.isVisible()


def test_the_mouse_wheel_never_changes_the_language(popup):
    made = picks(popup)
    popup.show_state(LookupState(1, TRANSLATED, "text", "译文", into="zh-Hans", chooses="translate_into"))
    at = QPointF(5, 5)
    wheel = QWheelEvent(at, at, QPoint(), QPoint(0, -120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase, False)
    popup.language.wheelEvent(wheel)
    assert popup.language.currentText() == "Chinese Simplified" and made == [] and not wheel.isAccepted()
