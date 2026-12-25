"""The settings window's Languages page (issue #2, docs/more-languages-prd.md F9 and F14).

Now it holds the speech models: for each, the languages it hears, its size
and whether it is on this PC, and the folder they are kept in, which the user
can change. A re-read model counts its helper, the voice detector, with it.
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


def heard(spec: models.ModelSpec) -> str:
    """The spoken languages the app gives the model (models.for_spoken), as people read them."""
    return {"x-asr-zh-en-480ms-int8": t("English and Chinese"), "sense-voice-small-2024-07-17": t("Japanese and Korean"),
            "parakeet-tdt-0.6b-v3-int8": t("European languages other than English"),
            "nemotron-3.5-asr-streaming-0.6b-560ms": t("Other languages")}[spec.key]


class LanguagesPage(Page):
    @property
    def title(self) -> str:
        return t("Languages")

    def __init__(self, settings: dict, pick_folder: Callable[[str], str | None] | None = None):
        super().__init__()
        self.group(t("Speech models"))
        self.states = [QLabel() for _ in models.recognizers()]
        for spec, state in zip(models.recognizers(), self.states):
            self.row(heard(spec), state)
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
        for spec, state in zip(models.recognizers(), self.states):
            missing = [one for one in models.with_helpers(spec) if models.quick_check(one, self.folder.root / one.key)]
            if missing:
                to_fetch = sum(file.size for one in missing for file in models.download_files(one))  # an archive is smaller
                state.setText(t("Not downloaded ({size})", size=megabytes(to_fetch)))
            else:
                state.setText(t("Downloaded ({size})", size=megabytes(size_of(models.with_helpers(spec)))))
        whole = str(self.folder.root)
        shown = QFontMetrics(settings_font("body")).elidedText(whole, Qt.TextElideMode.ElideMiddle, measure() // 2)
        self.folder_path.setText(shown)
        self.folder_path.setToolTip(whole)
