"""The question under the subtitle window's buttons: "PC audio sounds like Japanese. Switch?" (issue #2, PRD F15).

One row with Switch and No, on its own ground so it reads over any program.
It goes by itself after OFFER_SECONDS; the lines start below it meanwhile.
A second one says why nothing is translated, with Open settings and Not now,
and stays until it is answered or the session stops.
It only asks: what a click does is the app's (controller.py).
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.settings_parts import HAIRLINE
from realtime_subtitles.ui.spoken import Announcer

OFFER_SECONDS = 20  # Josh, 2026-12-26


class OfferBar(QWidget):
    """Used from the GUI thread only."""

    accepted = Signal()
    refused = Signal()
    gone = Signal()  # it shows no more, whatever the reason

    def __init__(self, parent: QWidget, yes: str = "", no: str = "", stays: bool = False):
        super().__init__(parent)
        self._space = theme.layout()
        self.setObjectName("offer")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        row = QHBoxLayout(self)
        inset = self._space["space_icon_gap"]
        row.setContentsMargins(self._space["space_pair_gap"], inset, inset, inset)
        row.setSpacing(self._space["space_mark_gap"])
        self.words = QLabel(self)
        self.words.setTextFormat(Qt.TextFormat.PlainText)
        self.switch_button, self.no_button = QPushButton(yes or t("Switch"), self), QPushButton(no or t("No"), self)
        self.no_button.setProperty("switch", True)  # outlined, as a source that is off: the second choice
        for widget in (self.words, self.switch_button, self.no_button):
            row.addWidget(widget)
        self.switch_button.clicked.connect(lambda: self._answer(self.accepted))
        self.no_button.clicked.connect(lambda: self._answer(self.refused))
        self._stays, self._announcer = stays, Announcer(self)
        self._timer = QTimer(self, singleShot=True, interval=OFFER_SECONDS * 1000)
        self._timer.timeout.connect(self.withdraw)
        self.hide()

    def set_look(self, look: theme.Look, font: QFont, button_style: str) -> None:
        """The theme's colors; button_style is the window's buttons' own."""
        self.setStyleSheet(button_style + f" #offer {{ background: {look.surface};"
                           f" border: {HAIRLINE}px solid {look.mark}; border-radius: {tokens.RADII['radius_small']}px; }}"
                           f" QLabel {{ color: {look.original}; }}")
        for widget in (self.words, self.switch_button, self.no_button):
            widget.setFont(font)

    def ask(self, words: str) -> None:
        self.words.setText(words)
        self.show()
        self._announcer.say([words])
        if not self._stays:
            self._timer.start()

    def fit(self, width: int) -> None:
        """As wide as its words, but never wider than this: then they wrap."""
        self.words.setWordWrap(False)
        self.words.setMinimumWidth(0)
        spare = width - self.layout().sizeHint().width()
        if spare < 0:
            needed = QFontMetrics(self.words.font()).horizontalAdvance(self.words.text())
            self.words.setWordWrap(True)
            self.words.setFixedWidth(max(1, needed + spare))
        else:
            self.words.setMaximumWidth(self.maximumWidth())
        self.layout().activate()
        self.adjustSize()

    def withdraw(self) -> None:
        if not self.isHidden():
            self._timer.stop()
            self.hide()
            self._announcer.say([])  # the same words may come again
            self.gone.emit()

    def _answer(self, answer) -> None:
        self.withdraw()
        answer.emit()
