"""The review of the cards due: a text, then its translation, then Again or Got it (docs/lookup-study.md F5).

It sits in the lookups window, in the list's place. The text can be heard
before it is answered. Space shows the translation, 1 is Again and 2 is Got
it; the keys reach the review itself, so no button takes the keyboard by a
click. A card answered Again comes once more at the end, as practice: its
date is set by the first answer. Each answer is kept as it is given, so a
review can stop at any time.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from realtime_subtitles.app.lookup_study import REVIEW_AT_ONCE
from realtime_subtitles.app.read_aloud import HISTORY
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.cards import Card
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.long_text import LongText
from realtime_subtitles.ui.read_aloud_buttons import SELECTED, TRANSLATION, ReadButton, SlowSwitch, with_button
from realtime_subtitles.ui.settings_parts import HelpText, settings_font
from realtime_subtitles.ui.typeface import font_for

LINES = 10  # a longer text scrolls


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
        column.setSpacing(space["space_settings_row"])
        self.place = QLabel()
        self.place.setFont(settings_font("help"))
        self.text, self.translation = LongText(settings_font("body"), LINES), LongText(settings_font("body"), LINES)
        self.read_text, self.read_translation = ReadButton(aloud, SELECTED), ReadButton(aloud, TRANSLATION)
        self.keys = HelpText(t("Keys: Space shows the translation, 1 is Again, 2 is Got it."))
        self.show_translation = QPushButton(t("Show translation"))
        self.again, self.got_it = QPushButton(t("Again")), QPushButton(t("Got it"))
        self.more, self.back = QPushButton(t("Review")), QPushButton(t("Back"))
        self.slow = SlowSwitch(aloud)
        self.slow.setHidden(aloud is None)
        column.addWidget(self.place)
        for label, button in ((self.text, self.read_text), (self.translation, self.read_translation)):
            label.label.setTextFormat(Qt.TextFormat.PlainText)
            column.addLayout(with_button(label, button))
        column.addWidget(self.keys)
        column.addSpacing(space["space_settings_section"] - space["space_settings_row"])
        row = QHBoxLayout()
        row.setSpacing(space["space_settings_row"])
        for button in (self.show_translation, self.again, self.got_it, self.more, self.back):
            button.setFont(settings_font("body"))
            row.addWidget(button)
        row.addWidget(self.slow)
        row.addStretch(1)
        column.addLayout(row)
        column.addStretch(1)
        for button in (self.show_translation, self.again, self.got_it, self.more, self.back, self.read_text,
                       self.read_translation, self.slow):
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.show_translation.clicked.connect(self._turn)
        self.again.clicked.connect(lambda: self._answer(False))
        self.got_it.clicked.connect(lambda: self._answer(True))
        self.more.clicked.connect(self.begin)
        self.back.clicked.connect(self.left)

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
        for widget in (self.text, self.keys, self.show_translation):
            widget.setVisible(asking)
        for widget in (self.translation, self.again, self.got_it):
            widget.hide()
        self.read_translation.withdraw()
        self.more.setVisible(not asking and bool(self._study.due()))
        if asking:
            card = self._cards[self._at]
            self.place.setText(t("{number} of {count}", number=self._at + 1, count=len(self._cards)))
            self.text.show_text(card.text, font_for(card.text, settings_font("body")))
            self.read_text.offer((HISTORY, "review", card.text, SELECTED), card.text, card.language)
        else:
            self.read_text.withdraw()
            self.place.setText(t("Review done. Got it: {known}. Again: {again}.", known=self._known,
                                 again=self._asked - self._known))
        self.setFocus()

    def _turn(self) -> None:
        card = self._cards[self._at]
        self.translation.show_text(card.translation, font_for(card.translation, settings_font("body")))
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
