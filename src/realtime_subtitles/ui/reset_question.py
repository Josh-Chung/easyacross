"""The question before settings go back to their defaults (issue #9, docs/reset-settings.md F3), and before a preset
is updated or deleted (issue #10).

It shows what will change, each value now and after, and changes nothing by
itself: only Restore, or the word it is given, says yes. Cancel is the default button, so Enter and
Esc both leave everything as it is. The rows scroll when there are many;
the buttons always show.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QGuiApplication
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.settings_parts import HelpText, Page, centered, measure, settings_font, style_sheet
from realtime_subtitles.ui.tray import APP_NAME, app_icon


class ResetQuestion(QDialog):
    """accepted: the user clicked Restore, or the button named instead of it."""

    def __init__(self, question: str, rows: list[tuple[str, str]], notes: list[str], parent: QWidget | None = None,
                 yes: str = ""):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setStyleSheet(style_sheet())
        body = Page()
        body.group(question)
        for name, words in rows:
            body.row(name, self._one_line(words))
        for note in notes:
            body.full_row(HelpText(note))
        scroller = QScrollArea()
        scroller.setWidget(body)
        scroller.setWidgetResizable(True)
        scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.restore_button, self.cancel_button = QPushButton(yes or t("Restore")), QPushButton(t("Cancel"))
        self.restore_button.setAutoDefault(False)  # Enter never says yes by itself
        self.cancel_button.setDefault(True)
        self.restore_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        space = theme.layout()
        buttons = centered(self.restore_button, self.cancel_button)
        buttons.setContentsMargins(*[space["space_settings_padding"]] * 4)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(scroller, 1)
        column.addLayout(buttons)
        size, bar = body.sizeHint(), space["space_settings_row"]  # the style sheet's scroll bar
        room = QGuiApplication.primaryScreen().availableGeometry().height() - 2 * space["space_window_margin"]
        scroller.setMinimumWidth(size.width() + bar)
        self.resize(size.width() + bar, min(size.height() + buttons.sizeHint().height(), room))
        self.cancel_button.setFocus()

    @staticmethod
    def _one_line(words: str) -> QLabel:
        """A long value, such as a path, is shortened in the middle, whole in its tooltip."""
        shown = QFontMetrics(settings_font("body")).elidedText(words, Qt.TextElideMode.ElideMiddle, measure())
        label = QLabel(shown)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setToolTip(words if shown != words else "")
        return label
