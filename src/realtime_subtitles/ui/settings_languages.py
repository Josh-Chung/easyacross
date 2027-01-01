"""The settings window's Languages page (issue #2, docs/more-languages-prd.md F9 and F14).

What each source speaks, what lines go into, and how two languages are heard
at once; every language is here, more than the subtitle window's menu lists.
A choice Windows makes says what it comes to: "Follow Windows (French)".
With loudspeakers the echo guard cannot work while the sources speak
different languages, so the page then names the ways out (F10).

Then the speech models: for each, the languages it hears, its size
and whether it is on this PC, and the folder they are kept in, which the user
can change. A re-read model counts its helper, the voice detector, with it.
"""

import copy
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QLabel

from realtime_subtitles.app.model_download import megabytes
from realtime_subtitles.app.model_folder import size_of
from realtime_subtitles.app.two_models import ACCURATE, AUTOMATIC, LIGHTER, opened, wants_lighter
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.choices import OFF, spoken_now, targets_now
from realtime_subtitles.translation.languages import languages
from realtime_subtitles.ui.language_menu import TRANSLATE_INTO, detect_note, language_name, spoken_codes, spoken_name
from realtime_subtitles.ui.model_folder import ModelFolder
from realtime_subtitles.ui.settings_parts import Choice, HelpText, Page, SearchChoice, measure, settings_font

FOLLOW_WINDOWS, SECOND = "follow_windows", "second"  # settings of [languages] (config/defaults.toml)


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
        self._settings = copy.deepcopy(settings)  # as the app has them, kept by reflect()
        self.group(t("Spoken language"))
        self.choices = {PC_AUDIO: Choice(), MICROPHONE: Choice(), TRANSLATE_INTO: SearchChoice(), SECOND: SearchChoice()}
        for source, label in ((PC_AUDIO, t("PC audio")), (MICROPHONE, t("Microphone"))):
            box = self.choices[source]
            for choice in (AUTOMATIC, EN_ZH, DETECT, *spoken_codes()):
                box.addItem("" if choice == AUTOMATIC else spoken_name(choice), choice)
            self.purpose(box, t("The language spoken in what this PC plays") if source == PC_AUDIO else t("The language you speak"))
            self.row(label, box)
        self.full_row(HelpText(t("Detect automatically finds the language by itself. {note}", note=detect_note())))
        self.echo_note = HelpText()
        self.full_row(self.echo_note)
        self.group(t("Translation"))
        for key, label, first in ((TRANSLATE_INTO, t("Translate into"), (FOLLOW_WINDOWS,)),
                                  (SECOND, t("Second language"), (AUTOMATIC, OFF))):
            for choice in (*first, *languages()):
                self.choices[key].addItem(language_name(choice) if choice in languages() else "", choice)
            if key == TRANSLATE_INTO:
                self.purpose(self.choices[key], t("The language of the line beneath each subtitle"))
            self.row(label, self.choices[key])
        self.full_row(HelpText(t("A line already in your language goes into the second one. Type to search the lists.")))
        self.group(t("Two languages at once"))
        self.two_at_once = Choice()
        for choice in (AUTOMATIC, ACCURATE, LIGHTER):
            self.two_at_once.addItem({ACCURATE: t("More accurate"), LIGHTER: t("Lighter")}.get(choice, ""), choice)
        self.row(t("Speech models used"), self.two_at_once)
        self.full_row(HelpText(t("It matters only when one source speaks a European language other than English and the "
                                 "other is not English and Chinese. More accurate then loads two large models, up to "
                                 "2 GB of memory. Lighter loads one for both, with more mistakes. Automatic is Lighter "
                                 "on a PC with 8 GB of memory or less.")))
        labels = {PC_AUDIO: t("PC audio"), MICROPHONE: t("Microphone"), TRANSLATE_INTO: t("Translate into"),
                  SECOND: t("Second language")}
        self.resets = {("languages", key): (label, lambda value, key=key: self._language_words(key, value))
                       for key, label in labels.items()}
        self.resets["speech_models", "two_at_once"] = (t("Speech models used"), self.two_at_once)
        self._show_choices()
        for key, box in self.choices.items():
            box.activated.connect(lambda index, key=key, box=box: self._chose("languages", key, box.itemData(index)))
        self.two_at_once.activated.connect(
            lambda index: self._chose("speech_models", "two_at_once", self.two_at_once.itemData(index)))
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

    def _chose(self, section: str, key: str, value: str) -> None:
        if value != self._settings[section][key]:
            self.changed.emit(section, key, value)  # what then holds comes back through reflect()

    def _language_words(self, key: str, value: str) -> str:
        """A choice in words; one Windows makes, as it will be once every language is at its default (#9)."""
        reset = {**self._settings, "languages": load_defaults()["languages"]}
        if value == FOLLOW_WINDOWS:
            return t("Follow Windows ({language})", language=language_name(targets_now(reset).yours))
        if value == AUTOMATIC:
            second = targets_now(reset).second
            chosen = spoken_name(spoken_now(reset, key)) if key != SECOND else language_name(second) if second else t("Off")
            return t("Automatic ({choice})", choice=chosen)
        box = self.choices[key]
        return box.itemText(box.findData(value)) if box.findData(value) >= 0 else value

    def _show_choices(self) -> None:
        """Every list at what holds, and what each automatic choice comes to."""
        chosen = self._settings["languages"]

        def by_itself(key: str) -> dict:
            return {**self._settings, "languages": {**chosen, key: FOLLOW_WINDOWS if key == TRANSLATE_INTO else AUTOMATIC}}

        for source in (PC_AUDIO, MICROPHONE):
            self.choices[source].setItemText(0, t("Automatic ({choice})", choice=spoken_name(spoken_now(by_itself(source), source))))
        self.choices[TRANSLATE_INTO].setItemText(
            0, t("Follow Windows ({language})", language=language_name(targets_now(by_itself(TRANSLATE_INTO)).yours)))
        second = targets_now(by_itself(SECOND)).second
        self.choices[SECOND].setItemText(0, t("Automatic ({choice})", choice=language_name(second) if second else t("Off")))
        self.choices[SECOND].setItemText(1, t("Off"))
        automatic = {**self._settings, "speech_models": {**self._settings["speech_models"], "two_at_once": AUTOMATIC}}
        self.two_at_once.setItemText(
            0, t("Automatic ({choice})", choice=t("Lighter") if wants_lighter(automatic) else t("More accurate")))
        for key, box in self.choices.items():
            box.setCurrentIndex(max(0, box.findData(chosen[key])))  # a value the app does not know counts as not chosen
        self.two_at_once.setCurrentIndex(max(0, self.two_at_once.findData(self._settings["speech_models"]["two_at_once"])))
        differ = len(opened(self._settings)) == 2 and \
            spoken_now(self._settings, PC_AUDIO) != spoken_now(self._settings, MICROPHONE)
        self.echo_note.say(t("The two sources hear different languages. With loudspeakers, the microphone then writes "
                             "nonsense from the PC audio: use headphones, or turn on Mute the microphone while PC audio "
                             "plays, under Sources.") if differ else "")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._show()  # a model may have been downloaded since

    def _chosen(self, folder: str) -> None:
        self._show()
        self.changed.emit("speech_models", "folder", folder)

    def reflect(self, section: str, key: str, value) -> None:
        if section in ("languages", "sources") or (section, key) == ("speech_models", "two_at_once"):
            self._settings[section][key] = value
            self._show_choices()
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
