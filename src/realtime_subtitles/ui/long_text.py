"""A text that scrolls once it is longer than its room: whole, never cut, and no taller than its lines allow."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea

from realtime_subtitles.ui.settings_parts import measure


class LongText(QScrollArea):
    """A label of the settings' measure, at most this many lines high; the mouse wheel and the keys scroll the rest."""

    def __init__(self, font: QFont, lines: int, color: str = ""):
        super().__init__()
        self._lines = lines
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        if color:
            self.label.setStyleSheet(f"color: {color};")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFixedWidth(measure())
        self.setWidget(self.label)
        self.label.setFont(font)

    def text(self) -> str:
        return self.label.text()

    def scrolls(self) -> bool:
        """Whether the text is longer than its room."""
        return self.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOn

    def show_text(self, text: str, font: QFont, lines: int = 0) -> None:
        """This text from its first line; lines: another number of them, from now on."""
        self._lines = lines or self._lines
        self.label.setFont(font)
        self.label.setText(text)
        most = QFontMetrics(font).lineSpacing() * self._lines
        width = self.width()
        height = self.label.heightForWidth(width)
        long = height > most
        if long:  # the bar takes its room from the text
            width -= self.verticalScrollBar().sizeHint().width()
            height = self.label.heightForWidth(width)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if long else
                                        Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if long else Qt.FocusPolicy.NoFocus)  # the arrow keys scroll it
        self.label.resize(width, height)  # not fixed: a fixed height would be the next text's least
        self.setFixedHeight(min(height, most))
        self.verticalScrollBar().setValue(0)
