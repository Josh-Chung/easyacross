"""The offer of the natural English voice (docs/natural-voice.md F4): a line and two buttons, in the window where a
text was just read by Windows' voice. Closing the window is no answer; No, thanks is one, and is kept."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from realtime_subtitles.app.model_download import megabytes
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.settings_parts import HelpText, settings_font


def voice_size() -> str:
    return megabytes(sum(file.size for file in models.voice_model().files))


class VoiceOffer(QWidget):
    """Hidden until the app's ReadAloud offers the voice in this window; without a ReadAloud, always."""

    resized = Signal()  # shown or hidden: the window may fit itself again

    def __init__(self, aloud, window: str):
        super().__init__()
        self._window = window
        self.line = HelpText(live=True)
        self.download, self.no = QPushButton(t("Download")), QPushButton(t("No, thanks"))
        space = theme.layout()
        row = QHBoxLayout()
        row.setSpacing(space["space_settings_row"])
        for button, purpose in ((self.download, t("Opens the download of the natural English voice")),
                                (self.no, t("Keeps Windows' voice, and does not ask again"))):
            button.setFont(settings_font("body"))
            button.setToolTip(purpose)
            button.setAccessibleDescription(purpose)
            row.addWidget(button)
        row.addStretch(1)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(space["space_settings_row"])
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
            self.line.say(t("A more natural English voice is available ({size}).", size=voice_size()))
            self.resized.emit()

    def withdraw(self) -> None:
        if not self.isHidden():
            self.hide()
            self.resized.emit()

    def _download(self) -> None:
        self.withdraw()
        self._aloud.download_asked.emit()

    def _refuse(self) -> None:
        self.withdraw()
        self._aloud.voice_refused.emit()
