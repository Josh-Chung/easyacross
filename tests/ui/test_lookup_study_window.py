"""The lookups window with earlier days, search, stars and the review; the star in the popup (docs/lookup-study.md)."""

import time
from datetime import date, datetime, timedelta

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QPushButton

from realtime_subtitles.app.lookup_study import LookupStudy
from realtime_subtitles.app.lookups import TRANSLATED, LookupState
from realtime_subtitles.infra.wording import SIMPLIFIED, TRADITIONAL
from realtime_subtitles.lookup.cards import Cards
from realtime_subtitles.lookup.history import Lookup, LookupHistory
from realtime_subtitles.ui import tokens
from realtime_subtitles.ui.lookup_history import AT_ONCE, LookupHistoryWindow
from realtime_subtitles.ui.lookup_popup import NO_STAR, SAVE_AND_STAR, LookupPopup
from realtime_subtitles.ui.reset_question import ResetQuestion
from tests.ui.test_interface_fit import clipped, language  # noqa: F401 -- each interface language
from tests.ui.test_interface_language import chinese, english_left, shown_texts  # noqa: F401

NOW = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)


def click(button):
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def lookup(text, translation="译", days=0):
    return Lookup(NOW - timedelta(days=days), text, translation, "en", "zh-Hans")


class Clock:
    day = date.today()

    def __call__(self):
        return self.day


@pytest.fixture
def study(qapp, tmp_path):
    settings = {"lookups": {"save": True}, "save_folder": {"path": str(tmp_path)}}
    made = LookupStudy(settings, LookupHistory(), tmp_path, tmp_path, run=lambda work: work(),
                       cards=Cards(tmp_path / "cards", today=Clock()))

    def save(on):
        settings["lookups"]["save"] = on
        made.setting_changed("lookups", "save", on)

    made.save = save
    made.turn_on_asked.connect(lambda: save(True))
    return made


@pytest.fixture
def window(study):
    made = LookupHistoryWindow(copy=lambda text: None, study=study)
    yield made
    made.close()
    made.deleteLater()


def texts(window):
    return [entry.text.text() for entry in window.entries]


def search(window, words):
    window.search.setText(words)
    window._soon.timeout.emit()


def test_lookups_sit_under_their_dates(window):
    window.open([lookup("a"), lookup("b"), lookup("c", days=1), lookup("d", days=40)])
    assert [one.text() for one in window._headings] == ["Today", "Yesterday", (NOW - timedelta(days=40)).date().isoformat()]
    assert texts(window) == ["a", "b", "c", "d"]


def test_search_finds_text_and_translation_in_both_languages_beyond_what_is_shown(window):
    many = [lookup(f"text {n}", days=n // 50) for n in range(300)]
    window.open([*many, lookup("the Lighthouse\nkeeper", "灯塔看守人", days=90)])
    assert len(window.entries) == AT_ONCE and not window.more.isHidden()
    for words in ("lighthouse keeper", "LIGHT", "灯塔"):
        search(window, words)
        assert texts(window) == ["the Lighthouse\nkeeper"], words
    search(window, "no such words")
    assert window.entries == [] and window.empty.text() and "Nothing found" in window.empty.text()
    search(window, "")
    click(window.more)
    assert len(window.entries) == 2 * AT_ONCE


def test_it_opens_within_a_second_and_searches_within_half_with_ten_thousand(window):
    many = [lookup("the old lighthouse keeper wrote one line " * 4 + str(n), "老灯塔看守人每晚写一行字" * 3, days=n // 28)
            for n in range(10_000)]
    began = time.perf_counter()
    window.open(many)
    opened = time.perf_counter() - began
    began = time.perf_counter()
    search(window, "line 9999")
    searched = time.perf_counter() - began
    print(f"opened in {opened:.2f} s, searched in {searched:.2f} s")
    assert texts(window) and opened < 1.0 and searched < 0.5


def test_while_saving_the_folder_button_stands_in_clear_s_place(window, study):
    asked = []
    window.folder_asked.connect(lambda: asked.append(True))
    window.open([lookup("a")])
    assert window.clear.isHidden()
    click(window.folder)
    assert asked == [True]
    study.save(False)
    assert window.folder.isHidden() and not window.clear.isHidden() and window.starred_only.isHidden()


def test_a_star_makes_a_card_and_starred_only_lists_them_even_without_their_file(window, study):
    window.open([lookup("a"), lookup("b")])
    click(window.entries[1].star)
    assert window.entries[1].star.is_on() and not window.entries[0].star.is_on()
    assert window.due.text() == "1 card is due today." and not window.review_button.isHidden()
    window.show_lookups([])  # the day's file was deleted
    window.starred_only.setChecked(True)
    assert texts(window) == ["b"] and window.entries[0].time.text() == "Next review: Today"
    click(window.entries[0].star)  # by a slip: it stays, to undo it
    assert texts(window) == ["b"] and not window.entries[0].star.is_on() and study.cards() == []
    click(window.entries[0].star)
    assert len(study.cards()) == 1


def test_a_star_while_saving_is_off_asks_and_only_a_yes_turns_it_on(window, study, tmp_path):
    study.save(False)
    window.open([lookup("a")])
    for button, stars in (("cancel_button", 0), ("restore_button", 1)):
        click(window.entries[0].star)
        [question] = [one for one in window.findChildren(ResetQuestion) if one.isVisible()]
        click(getattr(question, button))
        assert study.saving == bool(stars) and len(study.cards()) == stars and (tmp_path / "cards").exists() == bool(stars)


def test_forget_all_cards_asks_first(window, study):
    window.open([lookup("a")])
    click(window.entries[0].star)
    assert window.forget.isHidden()
    window.starred_only.setChecked(True)
    for button, left in (("cancel_button", 1), ("restore_button", 0)):
        click(window.forget)
        [question] = [one for one in window.findChildren(ResetQuestion) if one.isVisible()]
        click(getattr(question, button))
        assert len(study.cards()) == left


def begin(window, study, count):
    for number in range(count):
        study.toggle(lookup(f"card {number}", f"卡 {number}"))
    window.open([])
    click(window.review_button)
    return window.review


def test_a_review_by_keys_again_comes_once_more_and_every_answer_is_kept(window, study):
    review = begin(window, study, 3)
    assert window._browse.isHidden() and review.place.text() == "1 of 3" and review.translation.isHidden()
    first = review.text.text()
    QTest.keyClick(review, Qt.Key.Key_2)  # not before the translation shows
    assert review.place.text() == "1 of 3"
    for key in (Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_2):
        QTest.keyClick(review, Qt.Key.Key_Space)
        assert not review.translation.isHidden()
        QTest.keyClick(review, key)
    assert review.place.text() == "4 of 4" and review.text.text() == first
    QTest.keyClick(review, Qt.Key.Key_Space)
    QTest.keyClick(review, Qt.Key.Key_2)  # practice: its date stays tomorrow, from the first step
    assert review.text.text() == "Review done. Got it: 2. Again: 1." and review.more.isHidden()
    steps = {card.text: card.step for card in study.cards()}
    assert steps.pop(first) == 0 and set(steps.values()) == {1} and study.due() == []
    click(review.back)
    assert review.isHidden() and not window._browse.isHidden() and window.due.text() == "No cards are due today."


def test_a_card_is_in_the_subtitles_sizes_in_the_middle_and_stays_there(window, study, qapp):
    """Josh, 2026-12-30: the text was small, in a corner of the window."""
    review = begin(window, study, 1)
    for height in (0, 700):  # as small as it goes, and with room
        window.resize(window.width(), height)
        settle(qapp)
        seen = review.text.mapTo(review, review.text.rect().center())
        review._turn()
        settle(qapp)
        assert review.text.mapTo(review, review.text.rect().center()) == seen
        review._show()
    settle(qapp)

    def middle(widget):
        return widget.mapTo(review, widget.rect().center())

    before = middle(review.text)
    assert abs(before.x() - review.width() / 2) < review.width() / 10
    click(review.show_translation)
    settle(qapp)
    assert middle(review.text) == before and middle(review.translation).y() > before.y()
    assert review.text.geometry().bottom() < review.height() / 2 < review.translation.geometry().bottom()
    sizes = [area.label.font().pointSize() for area in (review.text, review.translation)]
    assert sizes == [tokens.TYPE_SIZES["size_original"], tokens.TYPE_SIZES["size_translation"]]


def test_a_long_card_is_set_smaller_then_scrolls_and_the_window_stays_on_the_screen(window, study, qapp):
    study.toggle(lookup("The old keeper wrote one line every night. " * 6, "老看守人每晚写一行字。" * 12))
    study.toggle(lookup("The old keeper wrote one line every night. " * 60, "老看守人每晚写一行字。" * 200))
    window.open([])
    click(window.review_button)
    for scrolls in (False, True):
        review = window.review
        review._turn()
        settle(qapp)
        assert review.text.label.font().pointSize() == tokens.TYPE_SIZES["size_heading"]
        assert review.text.scrolls() == scrolls
        assert window.screen().availableGeometry().height() >= window.frameGeometry().height()
        review._answer(True)


def choose_day(window, label):
    window.day.setCurrentIndex(window.day.findText(label))
    window.day.activated.emit(window.day.currentIndex())


def test_one_day_can_be_chosen_and_searched(window, study):
    old = (NOW - timedelta(days=40)).date().isoformat()
    many = [lookup("a"), lookup("b", days=1), lookup("c", days=1), lookup("d", days=40)]
    window.open(many)
    assert [window.day.itemText(n) for n in range(window.day.count())] == ["All days", "Today", "Yesterday", old]
    for label, left in (("Yesterday", ["b", "c"]), (old, ["d"]), ("Today", ["a"]), ("All days", ["a", "b", "c", "d"])):
        choose_day(window, label)
        assert texts(window) == left
    choose_day(window, "Yesterday")
    search(window, "c")
    assert texts(window) == ["c"]
    search(window, "")
    window.show_lookups([lookup("new"), *many])  # a new lookup leaves the choice
    assert texts(window) == ["b", "c"] and window.day.currentText() == "Yesterday"
    window.starred_only.setChecked(True)
    assert window.day.isHidden()
    window.starred_only.setChecked(False)
    window.show_lookups([lookup("a")])  # yesterday's file was deleted
    assert texts(window) == ["a"] and window.day.currentText() == "All days"
    study.save(False)
    assert window.day.isHidden()


def test_twenty_cards_at_once_then_the_next(window, study):
    review = begin(window, study, 23)
    assert review.place.text() == "1 of 20"
    for _ in range(20):
        click(review.show_translation)
        click(review.got_it)
    assert not review.more.isHidden()
    click(review.more)
    assert review.place.text() == "1 of 3"


def test_closing_in_the_middle_keeps_the_answers_and_opens_with_the_list(window, study):
    review = begin(window, study, 2)
    click(review.show_translation)
    click(review.got_it)
    window.close()
    assert len(study.due()) == 1
    window.open([lookup("a")])
    assert review.isHidden() and texts(window) == ["a"]


def test_an_answer_that_cannot_be_kept_leaves_the_card(window, study, monkeypatch):
    review = begin(window, study, 1)
    monkeypatch.setattr("realtime_subtitles.lookup.cards.os.fsync", lambda file: (_ for _ in ()).throw(OSError("full")))
    click(review.show_translation)
    click(review.got_it)
    assert review.place.text() == "1 of 1" and not review.got_it.isHidden()


@pytest.fixture
def popup(study):
    made = LookupPopup(copy=lambda text: None, study=study)
    made.show()
    yield made
    made.close()
    made.deleteLater()


DONE = LookupState(1, TRANSLATED, "word", "词", "zh-Hans", "translate_into", language="en")


def test_the_popup_s_star_shows_with_the_translation_and_keeps_the_lookup(popup, study):
    popup.show_state(LookupState(1, "translating", "word"))
    assert popup.star.isHidden()
    popup.show_state(DONE)
    click(popup.star)
    assert popup.star.is_on() and study.cards()[0].translation == "词"


def test_the_popup_asks_in_itself_while_saving_is_off(popup, study):
    study.save(False)
    popup.show_state(DONE)
    click(popup.star)
    buttons = popup._buttons
    assert "Save lookups" in popup.message.text() and buttons["copy"].isHidden() and not buttons[NO_STAR].isHidden()
    QTest.keyClick(popup, Qt.Key.Key_Escape)  # back to the lookup, as Cancel
    assert popup.isVisible() and not buttons["copy"].isHidden() and not study.saving
    click(popup.star)
    click(buttons[NO_STAR])
    assert not study.saving and not popup.star.is_on()
    click(popup.star)
    click(buttons[SAVE_AND_STAR])
    assert study.saving and popup.star.is_on() and not buttons["copy"].isHidden()


def settle(qapp):
    """Laid out, and what a rebuilt list left behind is gone."""
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    for _ in range(3):  # a list in a scroll area in a window: each is laid out after the one it holds
        qapp.processEvents()


def states(window, study, popup, qapp):
    """Every new state of the window and the popup, one after another."""
    study.save(False)
    popup.show_state(DONE)
    popup.star.click()
    yield popup
    window.open([lookup("a")])
    yield window
    window._ask_saving(lookup("a"))
    [question] = [one for one in window.findChildren(ResetQuestion) if one.isVisible()]
    yield question
    question.close()
    study.save(True)
    window.open([lookup("a"), lookup("b", days=1), *[lookup(f"c{n}", days=9) for n in range(150)]])
    yield window
    search(window, "zzz")
    yield window
    search(window, "")
    window.starred_only.setChecked(True)
    yield window
    study.toggle(lookup("a"))
    study.toggle(lookup("b"))
    study.toggle(lookup("c"))
    study.answer(study.due()[0], True)
    window._fill()
    yield window
    window._ask_forget()
    [question] = [one for one in window.findChildren(ResetQuestion) if one.isVisible()]
    yield question
    question.close()
    window._begin_review()
    yield window
    window.review._turn()
    yield window
    window.review._answer(True)
    window.review._turn()
    window.review._answer(False)
    window.review._turn()
    window.review._answer(True)
    yield window


def test_no_english_is_left_in_chinese(chinese, study, qapp):
    window, popup = LookupHistoryWindow(copy=lambda text: None, study=study), LookupPopup(copy=lambda text: None, study=study)
    popup.show()
    found = []
    try:
        for shown in states(window, study, popup, qapp):
            settle(qapp)
            theirs = [label for entry in window.entries for label in (entry.text, entry.translation)]
            theirs += [window.review.text.label, window.review.translation.label, popup.selected.label,
                       popup.translation.label, popup.language]
            found += shown_texts(shown, theirs)
        assert len(found) > 100 and english_left(found) == []
    finally:
        window.close()
        popup.close()


def test_every_state_fits_its_words(language, study, qapp):
    window, popup = LookupHistoryWindow(copy=lambda text: None, study=study), LookupPopup(copy=lambda text: None, study=study)
    popup.show()
    try:
        for number, shown in enumerate(states(window, study, popup, qapp)):
            settle(qapp)
            below = {label.text() for entry in window.entries for label in entry.findChildren(QLabel)}  # they scroll
            below |= {button.text() for entry in window.entries for button in entry.findChildren(QPushButton)}
            assert [words for words in clipped(shown) if words not in below] == [], number
            assert all(clipped(entry) == [] for entry in window.entries), number
    finally:
        window.close()
        popup.close()


def test_no_part_of_the_list_is_a_window_of_its_own_for_a_moment(window, qapp, monkeypatch):
    """2026-12-30: each star was, which made 100 lookups take 6 seconds."""
    from realtime_subtitles.ui import star_button

    alone, real = [], star_button.StarButton.setHidden
    monkeypatch.setattr(star_button.StarButton, "setHidden",
                        lambda button, hidden: (alone.append(button.isWindow()) if not hidden else None, real(button, hidden))[1])
    window.open([lookup("a"), lookup("b")])
    assert alone == [False, False]


def test_the_tray_and_the_reminder_open_the_review_itself_and_one_under_way_goes_on(window, study):
    """docs/review-reminder.md F2, F3."""
    window.open_review([lookup("a")])  # nothing due after all: the lookups show
    assert window.isVisible() and window.review.isHidden()
    window.close()
    for text in ("a", "b"):
        study.toggle(lookup(text))
    window.open_review([lookup("a")])
    assert window.isVisible() and not window.review.isHidden()
    first = window.review.text.text()
    QTest.keyClick(window.review, Qt.Key.Key_Space)
    QTest.keyClick(window.review, Qt.Key.Key_2)
    second = window.review.text.text()
    assert second != first
    window.open_review([lookup("a")])
    assert window.review.text.text() == second
