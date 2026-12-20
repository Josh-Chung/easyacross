"""The settings window's Languages page (issue #2, docs/more-languages-prd.md F9 and F14).

Now it holds the speech models: for each, its size and whether it is on this
PC, and the folder they are kept in, which the user can change.
"""

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QLabel

from realtime_subtitles.app.model_download import megabytes
from realtime_subtitles.app.model_folder import size_of
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.ui.model_folder import ModelFolder
from realtime_subtitles.ui.settings_parts import HelpText, Page, measure, settings_font


class LanguagesPage(Page):
    @property
    def title(self) -> str:
        return t("Languages")

    def __init__(self, settings: dict, pick_folder: Callable[[str], str | None] | None = None):
        super().__init__()
        self.group(t("Speech models"))
        self.states = [QLabel(), QLabel()]
        for label, state in zip((t("English and Chinese"), t("Other languages")), self.states):
            self.row(label, state)
        self.folder_path = QLabel()  # one line: a long path is shortened in the middle, whole in its tooltip
        self.row(t("Folder"), self.folder_path)
        self.folder = ModelFolder(self, settings["speech_models"]["folder"], pick_folder)
        self.full_row(HelpText(t("A model loads fastest from a drive inside the PC; from a slow USB drive it can take "
                                 "minutes.")))
        self.folder.chosen.connect(self._chosen)
        self._show()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._show()  # a model may have been downloaded since

    def _chosen(self, folder: str) -> None:
        self._show()
        self.changed.emit("speech_models", "folder", folder)

    def reflect(self, section: str, key: str, value) -> None:
        if (section, key) == ("speech_models", "folder"):
            self.folder.reflect(value)
            self._show()

    def _show(self) -> None:
        for spec, state in zip(models.app_models(), self.states):
            if models.quick_check(spec, self.folder.root / spec.key):
                to_fetch = sum(file.size for file in models.download_files(spec))  # an archive is smaller than its files
                state.setText(t("Not downloaded ({size})", size=megabytes(to_fetch)))
            else:
                state.setText(t("Downloaded ({size})", size=megabytes(size_of([spec]))))
        whole = str(self.folder.root)
        shown = QFontMetrics(settings_font("body")).elidedText(whole, Qt.TextElideMode.ElideMiddle, measure() // 2)
        self.folder_path.setText(shown)
        self.folder_path.setToolTip(whole)
