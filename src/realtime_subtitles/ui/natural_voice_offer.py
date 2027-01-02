"""The offer of the natural English voice (docs/natural-voice.md F4): a question in a box of its own, in the window
where a text was just read. Closing the window is no answer; Don't ask again is one, and is kept."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from realtime_subtitles.app.model_download import megabytes
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.settings_parts import HAIRLINE, HelpText, measure, settings_font
from realtime_subtitles.ui.spoken import Announcer


def voice_size() -> str:
    return megabytes(sum(file.size for file in models.voice_model().files))


class VoiceOffer(QFrame):
    """Hidden until the app's ReadAloud offers the voice in this window; without a ReadAloud, always."""

    resized = Signal()  # shown or hidden: the window may fit itself again

    def __init__(self, aloud, window: str):
        super().__init__()
        self._window = window
        space = theme.layout()
        inset = space["space_popup_notice"]
        self.setObjectName("voiceOffer")  # a box, so that it is not taken for the text that was read
        self.setStyleSheet(f"#voiceOffer {{ border: {HAIRLINE}px solid {theme.settings_colors()['text_help']};"
                           f" border-radius: {tokens.RADII['radius_small']}px; }}")
        self.question, self.line, self._announcer = QLabel(t("Hear English in a more natural voice?")), HelpText(), Announcer(self)
        self.question.setFont(settings_font("body"))
        self.line.setFixedWidth(measure() - 2 * inset)
        self.download, self.no = QPushButton(t("Download voice...")), QPushButton(t("Don't ask again"))
        row = QHBoxLayout()
        row.setSpacing(space["space_settings_row"])
        for button, purpose in ((self.download, t("Opens the download of the natural English voice")),
                                (self.no, t("Closes this question for good. Settings, General can still download the voice"))):
            button.setFont(settings_font("body"))
            button.setToolTip(purpose)
            button.setAccessibleDescription(purpose)
            row.addWidget(button)
        row.addStretch(1)
        column = QVBoxLayout(self)
        column.setContentsMargins(*[inset] * 4)
        column.setSpacing(space["space_settings_row"])
        column.addWidget(self.question)
        column.addWidget(self.line)
        column.addLayout(row)
        self.hide()
        if aloud is not None:
            aloud.voice_offered.connect(self._show)
            self.download.clicked.connect(self._download)
            self.no.clicked.connect(self._refuse)
            self._aloud = aloud

    def _show(self, window: str) -> None:
        if window == self._window:
            self.show()
            self.line.say(t("It sounds more like a person, and it is free. It is downloaded once ({size}), then reads on this PC "
                            "without internet.", size=voice_size()))
            self._announcer.say([self.question.text(), self.line.words])
            self.resized.emit()

    def withdraw(self) -> None:
        if not self.isHidden():
            self.hide()
            self._announcer.say([])  # the same words may come again
            self.resized.emit()

    def _download(self) -> None:
        self.withdraw()
        self._aloud.download_asked.emit()

    def _refuse(self) -> None:
        self.withdraw()
        self._aloud.voice_refused.emit()
