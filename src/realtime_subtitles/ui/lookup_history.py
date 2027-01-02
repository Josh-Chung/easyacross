"""The lookups window (#7, F5; docs/lookup-study.md F2): each lookup, newest first, under its date.

Opened from the tray's Lookups... Each lookup shows its time, the selected
text whole and its translation, with Copy for the translation. A speaker
button beside each text reads it aloud (docs/read-aloud.md). Both texts can
also be selected, and show as typed, never as markup. As in the popup,
the translation ranks first, in the body style; the time and the selected
text sit in the help style. Lookups are a section's gap apart, more than the
gap inside one (H2). The window only shows what it is given; the study
(app/lookup_study.py) knows where the lookups are kept. While Save lookups
is off they are this run's, in memory only, and Clear asks to forget them.
While it is on, earlier days come from the daily files, which are the
user's, so Open save folder stands in Clear's place; and the starred
lookups can be listed and reviewed (ui/card_review.py), in this window.

A list of the days that have lookups, beside the search, shows one day (Josh,
2026-12-30). It shows AT_ONCE lookups; Show more adds as many. A search is over all of
them, a moment after the last key.

It grows to show its lookups whole, as it opens and as one arrives, up to
the screen's height, and scrolls past that; it never shrinks under a size
the user chose. Qt's scroll area keeps the size its contents had when first
measured, so the window measures them itself (Josh, 2026-12-19: opened, it
could not show even one lookup).
"""

from datetime import date, datetime, timedelta
from typing import Callable

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget

from realtime_subtitles.app.read_aloud import HISTORY
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.cards import Card
from realtime_subtitles.lookup.history import Lookup
from realtime_subtitles.lookup.saved_lookups import matching
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.card_review import CardReview
from realtime_subtitles.ui.natural_voice_offer import VoiceOffer
from realtime_subtitles.ui.read_aloud_buttons import SELECTED, TRANSLATION, ReadButton, SlowSwitch, with_button
from realtime_subtitles.ui.reset_question import ResetQuestion
from realtime_subtitles.ui.settings_parts import HelpText, SearchChoice, measure, settings_font, style_sheet
from realtime_subtitles.ui.star_button import StarButton, why_saving
from realtime_subtitles.ui.tray import APP_NAME, app_icon
from realtime_subtitles.ui.typeface import font_for

AT_ONCE = 50  # lookups shown at first, and added by Show more: 100 took 0.9 s to open (2026-12-30)
SEARCH_AFTER_MS = 150  # after the last key


def day_name(day: date, today: date) -> str:
    """A date over its lookups; older ones as the daily files are named."""
    return t("Today") if day == today else t("Yesterday") if day == today - timedelta(days=1) else day.isoformat()


def _text(font: QFont, color: str = "") -> QLabel:
    """A lookup's own words: wrapped at the measure, selectable, and plain text whatever they hold."""
    label = QLabel()
    label.setFont(font)
    label.setWordWrap(True)
    label.setFixedWidth(measure())
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if color:
        label.setStyleSheet(f"color: {color};")
    return label


def _of(card: Card) -> Lookup:
    """A card as the list shows it."""
    return Lookup(datetime.combine(card.starred, datetime.min.time()), card.text, card.translation, card.language, card.into)


def _row(*widgets: QWidget, stretch_first: bool = False) -> QWidget:
    held = QWidget()
    line = QHBoxLayout(held)
    line.setContentsMargins(0, 0, 0, 0)
    line.setSpacing(theme.layout()["space_settings_row"])
    for widget in widgets:
        line.addWidget(widget)
    line.setStretch(0, 1) if stretch_first else line.addStretch(1)
    return held


class _Scroller(QScrollArea):
    """Its size hint is its contents' size now, not as they were first measured."""

    def sizeHint(self) -> QSize:
        frame = 2 * self.frameWidth()
        return self.widget().sizeHint() + QSize(frame + self.verticalScrollBar().sizeHint().width(), frame)


class _Entry(QWidget):
    """One lookup: its time (or, for a card, its next review), the selected text, its translation, Copy and a star."""

    def __init__(self, lookup: Lookup, when: str, copy: Callable[[str], None], aloud, study):
        super().__init__()
        help_color = theme.settings_colors()["text_help"]
        lines = QVBoxLayout(self)
        lines.setContentsMargins(0, 0, 0, 0)
        lines.setSpacing(theme.layout()["space_settings_row"])
        self.time, self.text = _text(settings_font("help"), help_color), _text(settings_font("help"), help_color)
        self.translation = _text(settings_font("body"))
        self.time.setText(when)
        for label, words in ((self.text, lookup.text), (self.translation, lookup.translation)):
            label.setFont(font_for(words, label.font()))
            label.setText(words)
        self.copy = QPushButton(t("Copy"))
        self.copy.clicked.connect(lambda: copy(lookup.translation))
        row = QHBoxLayout()
        self.star = StarButton(study)
        row.addWidget(self.copy)
        row.addWidget(self.star)
        row.addStretch(1)
        self.read_text, self.read_translation = ReadButton(aloud, SELECTED), ReadButton(aloud, TRANSLATION)
        lines.addWidget(self.time)
        lines.addLayout(with_button(self.text, self.read_text))
        lines.addLayout(with_button(self.translation, self.read_translation))
        lines.addLayout(row)
        # Only now, in their places: a button shown before that is a window of its own for a moment
        self.star.offer(lookup)
        self.read_text.offer((HISTORY, lookup, SELECTED), lookup.text, lookup.language)
        self.read_translation.offer((HISTORY, lookup, TRANSLATION), lookup.translation, lookup.into)


class LookupHistoryWindow(QWidget):
    """The lookups from the tray, newest first, each with Copy and a star; search, the cards and their review."""

    clear_asked = Signal()
    undo_asked = Signal()
    undo_gone = Signal()  # what was cleared can no longer come back
    folder_asked = Signal()  # Open save folder

    def __init__(self, copy: Callable[[str], None] | None = None, aloud=None, study=None):
        """aloud: the app's ReadAloud; without one, no speaker button shows. study: the app's LookupStudy; without
        one, no star, no cards."""
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle(t("Lookups - {app}", app=APP_NAME))
        self.setWindowIcon(app_icon())
        self.setStyleSheet(style_sheet())
        self._copy = copy or (lambda text: QGuiApplication.clipboard().setText(text))
        self._aloud, self._study = aloud, study
        self._lookups: list[Lookup] = []  # all it was given
        self._found: list[tuple[Lookup, Card | None]] = []  # those the search and Starred only leave
        self.entries: list[_Entry] = []
        self._headings: list[QLabel] = []
        space = theme.layout()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*[space["space_settings_padding"]] * 4)
        self._browse = QWidget()
        outer.addWidget(self._browse)
        self.voice_offer = VoiceOffer(aloud, HISTORY)
        column = QVBoxLayout(self._browse)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(space["space_settings_section"])
        self.note, self.empty = HelpText(), HelpText()
        self._list = QWidget()
        self._rows = QVBoxLayout(self._list)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(space["space_settings_section"])
        self._rows.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroller = _Scroller()
        self.scroller.setWidget(self._list)
        self.scroller.setWidgetResizable(True)
        self.scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroller.setMinimumWidth(measure() + ReadButton(None, SELECTED).width() + 2 * space["space_settings_row"])  # the style sheet's scroll bar
        for widget in (self.note, self._search_row(), self._due_row(), self.empty, self.scroller):
            column.addWidget(widget)
        column.setStretchFactor(self.scroller, 1)
        column.addLayout(self._button_row())
        self.review = None
        if study is not None:
            self.review = CardReview(study, aloud)
            self.review.hide()
            self.review.left.connect(self._end_review)
            outer.addWidget(self.review)
            study.cards_changed.connect(self._cards_changed)
            study.saving_changed.connect(self.set_saving)
        outer.addWidget(self.voice_offer)  # below the list, and below a card
        self.set_saving(study is not None and study.saving)

    def _search_row(self) -> QWidget:
        self.search = QLineEdit()
        self.search.setFont(settings_font("body"))
        self.search.setPlaceholderText(t("Search"))
        self.search.setAccessibleName(t("Search"))
        self.search.setClearButtonEnabled(True)
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(SEARCH_AFTER_MS)
        self._soon.timeout.connect(self._fill)
        self.search.textChanged.connect(lambda: self._soon.start())
        self.starred_only = QCheckBox(t("Starred only"))
        self.starred_only.setFont(settings_font("body"))
        self.starred_only.toggled.connect(lambda: self._fill())
        self.day = SearchChoice()
        self.day.setFont(settings_font("body"))
        self.day.setAccessibleName(t("Day"))
        self.day.activated.connect(lambda: self._fill())
        self._days: tuple | None = None  # the days it lists, and which of them was today
        return _row(self.search, self.day, self.starred_only, stretch_first=True)

    def _list_days(self) -> None:
        """All days, then each day that has lookups, newest first; the day chosen stays chosen while it has some."""
        today = date.today()
        days = tuple(sorted({lookup.time.date() for lookup in self._lookups}, reverse=True)), today
        self.day.setHidden(not self._saving or self.starred_only.isChecked())  # a card is not one day's
        if days == self._days:
            return
        self._days, chosen = days, self.day.currentData()
        self.day.clear()
        self.day.addItem(t("All days"), None)
        for day in days[0]:
            self.day.addItem(day_name(day, today), day.isoformat())
        self.day.setCurrentIndex(max(0, self.day.findData(chosen)) if chosen else 0)

    def _of_the_day(self) -> list[Lookup]:
        chosen = self.day.currentData() if self._saving else None
        return [one for one in self._lookups if one.time.date().isoformat() == chosen] if chosen else self._lookups

    def _due_row(self) -> QWidget:
        self.due = QLabel()
        self.due.setFont(settings_font("body"))
        self.review_button = QPushButton(t("Review"))
        self.review_button.setFont(settings_font("body"))
        self.review_button.clicked.connect(self._begin_review)
        self._due_line = _row(self.due, self.review_button)
        return self._due_line

    def _button_row(self) -> QHBoxLayout:
        self.clear, self.folder = QPushButton(t("Clear")), QPushButton(t("Open save folder"))
        self.undo = QPushButton(t("Undo"))  # beside Clear, so a double click there never brings the lookups back
        self.undo.hide()
        self.undo.clicked.connect(self._undo)
        self.forget, self.more = QPushButton(t("Forget all cards...")), QPushButton(t("Show more"))
        self.clear.clicked.connect(self._clear)
        self.folder.clicked.connect(self.folder_asked)
        self.forget.clicked.connect(self._ask_forget)
        self.more.clicked.connect(self._show_more)
        self.slow = SlowSwitch(self._aloud)
        self.slow.setHidden(self._aloud is None)
        row = QHBoxLayout()
        row.setSpacing(theme.layout()["space_settings_row"])
        for widget in (self.more, self.clear, self.undo, self.folder, self.forget, self.slow):
            row.addWidget(widget)
        row.addStretch(1)
        return row

    def set_saving(self, on: bool) -> None:
        """Save lookups: what the window shows and offers while it is on."""
        self.note.say(t("Your saved lookups, newest first. They are in the daily files in the save folder; deleting a "
                        "day's file takes that day out of this list.") if on else
                      t("The lookups of this run, newest first. They are kept in memory only, so quitting the "
                        "app clears them."))
        self._saving = on
        if on:
            self._end_undo()
        self._list_days()
        self.clear.setHidden(on)
        self.folder.setHidden(not on)
        cards = on and self._study is not None
        self.starred_only.setHidden(not cards)
        if not cards:
            self.starred_only.setChecked(False)
            self._end_review()
        if self.isVisible():  # not at the app's start: a damaged cards file is told once the tray is there to tell it
            self._show_due()

    def _show_due(self) -> None:
        """How many cards are due, with Review; nothing while there are no cards."""
        cards = self._study.cards() if self._study is not None else []
        count = len(self._study.due()) if cards else 0
        self._due_line.setHidden(not cards)
        self.due.setText(t("No cards are due today.") if not count else t("1 card is due today.") if count == 1 else
                         t("{count} cards are due today.", count=count))
        self.review_button.setHidden(not count)
        self.forget.setHidden(not (cards and self.starred_only.isChecked()))

    def _cards_changed(self) -> None:
        """A star or an answer. A card whose star was taken away stays in the list, so a slip can be undone there."""
        if not self.isVisible():
            return
        self._show_due()
        shown = {card.text for _, card in self._found if card is not None}
        if self.starred_only.isChecked() and any(card.text not in shown for card in self._study.cards()):
            self._fill()

    def _begin_review(self) -> None:
        self._stop_reading()
        self._browse.hide()
        self.review.show()
        self.review.begin()

    def _end_review(self) -> None:
        if self.review is not None and not self.review.isHidden():
            self._stop_reading()
            self.review.hide()
            self._browse.show()
            if self.isVisible():
                self._fill()

    def _ask_saving(self, lookup: Lookup) -> None:
        """A star while Save lookups is off: why it needs saving; only a yes turns it on."""
        question = ResetQuestion(t("Turn on Save lookups?"), [], [why_saving()], self, yes=t("Turn on and star"))
        question.accepted.connect(lambda: self._study.turn_on_and_star(lookup))
        question.open()

    def _ask_forget(self) -> None:
        question = ResetQuestion(t("Forget all cards?"), [], [t("Every star and review date is deleted. The lookups in your "
                                                               "daily files stay.")], self, yes=t("Forget all cards"))
        question.accepted.connect(self._forget)
        question.open()

    def _forget(self) -> None:
        self._study.forget_all()
        self._fill()

    def _clear(self) -> None:
        self._stop_reading()
        self.undo.show()
        self.clear_asked.emit()

    def _undo(self) -> None:
        self.undo.hide()
        self.undo_asked.emit()

    def _end_undo(self) -> None:
        if not self.undo.isHidden():
            self.undo.hide()
            self.undo_gone.emit()

    def _stop_reading(self) -> None:
        if self._aloud is not None:
            self._aloud.stop(HISTORY)

    def hideEvent(self, event) -> None:
        """However it closes, a reading that began here stops."""
        super().hideEvent(event)
        if not self.isMinimized():
            self._stop_reading()
            self.voice_offer.hide()
            self._end_review()
            self._end_undo()

    def open(self, lookups: list[Lookup]) -> None:
        """Shown with these lookups, newest first, tall enough for them within the screen."""
        self._show(lookups)
        self.show()
        self._fit()
        self.raise_()
        self.activateWindow()

    def open_review(self, lookups: list[Lookup]) -> None:
        """Opened at the review of the cards due: from the tray, or a click on the reminder. One under way goes on."""
        self.open(lookups)
        if self.review is not None and self.review.isHidden() and self._study.due():
            self._begin_review()

    def show_lookups(self, lookups: list[Lookup]) -> None:
        """The history changed: an open window follows it; a closed one builds nothing until it opens."""
        if self.isVisible():
            self._show(lookups)
            self._fit()

    def _show(self, lookups: list[Lookup]) -> None:
        self._lookups = lookups
        self._fill()

    def _fill(self) -> None:
        """What the day, the search and Starred only leave, from the newest; as many as were shown."""
        self._soon.stop()
        self._list_days()
        shown = max(AT_ONCE, len(self.entries))
        for widget in self.entries:
            self._rows.removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self.entries, self._headings = [], []
        words = self.search.text()
        if self.starred_only.isChecked():
            cards = {_of(card): card for card in self._study.cards()}
            self._found = [(lookup, cards[lookup]) for lookup in matching(list(cards), words)]
        else:
            self._found = [(lookup, None) for lookup in matching(self._of_the_day(), words)]
        self._add(shown)
        self.empty.say("" if self._found else self._why_empty(words))
        self.scroller.setHidden(not self._found)
        self.clear.setEnabled(bool(self._lookups))
        self._show_due()

    def _why_empty(self, words: str) -> str:
        if self._study is not None and self._study.loading:
            return t("Reading earlier days...")
        if words.strip():
            return t("Nothing found.")
        if not self.undo.isHidden():
            return t("Cleared. Closing this window forgets them.")
        return t("No starred lookups yet. The star beside a lookup makes it a card to learn.") if self.starred_only.isChecked() \
            else t("No lookups yet.")

    def _add(self, count: int) -> None:
        """The next lookups, each day's under its date."""
        today, start = date.today(), len(self.entries)
        for lookup, card in self._found[start:start + count]:
            day = lookup.time.date()
            begins = card is None and self._saving and (not self.entries or day != self._last_day)
            self._last_day = day
            when = lookup.time.strftime("%H:%M:%S") if card is None else t("Learned") if card.due is None else \
                t("Next review: {date}", date=day_name(card.due, today) if card.due == today else card.due.isoformat())
            entry = _Entry(lookup, when, self._copy, self._aloud, self._study)
            if begins:  # inside the day's first lookup, so it sits closer to its own day than to the one before (H2)
                heading = QLabel(day_name(day, today))
                heading.setFont(settings_font("heading"))
                entry.layout().insertWidget(0, heading)
                self._headings.append(heading)
            entry.star.needs_saving.connect(self._ask_saving)
            self.entries.append(entry)
            self._rows.addWidget(entry)
        self.more.setHidden(len(self.entries) >= len(self._found))

    def _show_more(self) -> None:
        self._add(AT_ONCE)

    def _fit(self) -> None:
        """Grown to show every lookup, within the screen it is on, which it is kept inside; never shrunk."""
        self.scroller.updateGeometry()
        self.layout().activate()
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        margin = theme.layout()["space_window_margin"]
        frame = self.frameGeometry().height() - self.height()  # the title bar and borders
        wanted = min(self.sizeHint().height(), screen.height() - 2 * margin - frame)
        if wanted > self.height():
            self.resize(self.width(), wanted)
        bottom = screen.bottom() - margin
        if self.frameGeometry().bottom() > bottom:
            self.move(self.x(), max(screen.top() + margin, bottom - self.frameGeometry().height()))
