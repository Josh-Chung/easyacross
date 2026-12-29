"""The review of the cards due: a text, then its translation, then Again or Got it (docs/lookup-study.md F5).

It fills the lookups window, in the list's place, in the subtitles' own sizes
(Josh, 2026-12-30): the text sits just above the middle and its translation
just below, so the text does not move as the translation shows. A long one is
set smaller, and scrolls past its lines. The text can be heard
before it is answered. Space shows the translation, 1 is Again and 2 is Got
it; the keys reach the review itself, so no button takes the keyboard by a
click. A card answered Again comes once more at the end, as practice: its
date is set by the first answer. Each answer is kept as it is given, so a
review can stop at any time.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from realtime_subtitles.app.lookup_study import REVIEW_AT_ONCE
from realtime_subtitles.app.read_aloud import HISTORY
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.cards import Card
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.long_text import LongText
from realtime_subtitles.ui.read_aloud_buttons import SELECTED, TRANSLATION, ReadButton, SlowSwitch
from realtime_subtitles.ui.settings_parts import HelpText, centered, measure, settings_font
from realtime_subtitles.ui.typeface import font_for

LINES, LONG_LINES = 4, 7  # in the card's own size, and in the smaller one of a longer text; past that it scrolls


class CardReview(QWidget):
    """begin() asks the cards due; left: Back, to the list."""

    left = Signal()

    def __init__(self, study, aloud=None):
        super().__init__()
        self._study, self._aloud = study, aloud
        self._cards: list[Card] = []
        self._at, self._asked, self._known = 0, 0, 0  # the card shown; how many come once; how many were Got it
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        space = theme.layout()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(space["space_settings_section"])
        self.place = QLabel()
        self.place.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.place.setFont(settings_font("help"))
        self.text, self.translation = LongText(settings_font("card"), LINES), LongText(settings_font("card_translation"), LINES)
        self.read_text, self.read_translation = ReadButton(aloud, SELECTED), ReadButton(aloud, TRANSLATION)
        self.keys = HelpText(t("Space shows the translation; 1 is Again, 2 is Got it."))
        self.show_translation = QPushButton(t("Show translation"))
        self.again, self.got_it = QPushButton(t("Again")), QPushButton(t("Got it"))
        self.more, self.back = QPushButton(t("Review")), QPushButton(t("Back"))
        self.slow = SlowSwitch(aloud)
        self.slow.setHidden(aloud is None)
        column.addWidget(self.place)
        keeps = self.translation.sizePolicy()
        keeps.setRetainSizeWhenHidden(True)  # its place is kept while it is hidden, so nothing moves in a small window either
        self.translation.setSizePolicy(keeps)
        above, below = QVBoxLayout(), QVBoxLayout()  # as high as each other: the text's foot stays in the middle
        above.addStretch(1)
        above.addLayout(self._in_the_middle(self.text, self.read_text))
        below.addLayout(self._in_the_middle(self.translation, self.read_translation))
        below.addStretch(1)
        column.addLayout(above, 1)
        column.addLayout(below, 1)
        self.keys.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.keys, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addLayout(centered(self.show_translation, self.again, self.got_it, self.more, self.back, self.slow))
        for button in (self.show_translation, self.again, self.got_it, self.more, self.back, self.read_text,
                       self.read_translation, self.slow):
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.show_translation.clicked.connect(self._turn)
        self.again.clicked.connect(lambda: self._answer(False))
        self.got_it.clicked.connect(lambda: self._answer(True))
        self.more.clicked.connect(self.begin)
        self.back.clicked.connect(self.left)

    @staticmethod
    def _in_the_middle(words: LongText, button: ReadButton) -> QHBoxLayout:
        words.label.setTextFormat(Qt.TextFormat.PlainText)
        row = QHBoxLayout()
        row.setSpacing(theme.layout()["space_settings_row"])
        row.addStretch(1)
        row.addWidget(words)
        row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        row.addStretch(1)
        return row

    @staticmethod
    def _show_words(area: LongText, words: str, job: str) -> None:
        """In the job's size, or the smaller one when it takes more than LINES; one line is as wide as its words, so
        it stands in the middle."""
        for size, lines in ((job, LINES), ("card_long", LONG_LINES)):
            font = font_for(words, settings_font(size))
            taken = QFontMetrics(font).boundingRect(0, 0, measure(), 0, Qt.TextFlag.TextWordWrap, words)
            if taken.height() <= lines * QFontMetrics(font).lineSpacing():
                break
        one_line = taken.height() <= QFontMetrics(font).lineSpacing()
        area.setFixedWidth(min(measure(), taken.width() + theme.layout()["space_settings_row"]) if one_line else measure())
        area.show_text(words, font, lines)

    def begin(self) -> None:
        """The cards due today, the longest overdue first."""
        self._cards = self._study.due()[:REVIEW_AT_ONCE]
        self._at, self._asked, self._known = 0, len(self._cards), 0
        self._show()

    def _show(self) -> None:
        """The card at hand, its translation still hidden; after the last, how it went."""
        if self._aloud is not None:
            self._aloud.stop(HISTORY)
        asking = self._at < len(self._cards)
        for widget in (self.place, self.keys, self.show_translation):
            widget.setVisible(asking)
        for widget in (self.translation, self.again, self.got_it):
            widget.hide()
        self.read_translation.withdraw()
        self.more.setVisible(not asking and bool(self._study.due()))
        if asking:
            card = self._cards[self._at]
            self.place.setText(t("{number} of {count}", number=self._at + 1, count=len(self._cards)))
            self._show_words(self.text, card.text, "card")
            self._show_words(self.translation, card.translation, "card_translation")
            self.read_text.offer((HISTORY, "review", card.text, SELECTED), card.text, card.language)
        else:
            self.read_text.withdraw()
            self._show_words(self.text, t("Review done. Got it: {known}. Again: {again}.", known=self._known,
                                          again=self._asked - self._known), "card_translation")
            self._show_words(self.translation, "", "card_translation")
        self.setFocus()

    def _turn(self) -> None:
        card = self._cards[self._at]
        self.read_translation.offer((HISTORY, "review", card.text, TRANSLATION), card.translation, card.into)
        self.show_translation.hide()
        for widget in (self.translation, self.again, self.got_it):
            widget.show()
        self.setFocus()

    def _answer(self, known: bool) -> None:
        if self._at < self._asked:  # its first time; after that it is practice
            if not self._study.answer(self._cards[self._at], known):
                return  # not kept: the card stays, to answer again
            self._known += known
            if not known:
                self._cards.append(self._cards[self._at])
        self._at += 1
        self._show()

    def keyPressEvent(self, event) -> None:
        """Space, 1 and 2, whatever has the keyboard in the review; a held key answers once."""
        turned, key = not self.again.isHidden(), event.key()
        if event.isAutoRepeat():
            return
        if key == Qt.Key.Key_Space and not self.show_translation.isHidden():
            self._turn()
        elif turned and key in (Qt.Key.Key_1, Qt.Key.Key_2):
            self._answer(key == Qt.Key.Key_2)
        else:
            super().keyPressEvent(event)
