"""The Updates page: whether to look for new versions, and every version there is (docs/app-updates.md F7)."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui.long_text import LongText
from realtime_subtitles.ui.settings_parts import Choice, HelpText, Page, WarningText, settings_font
from realtime_subtitles.ui.update_window import day, news
from realtime_subtitles.updates.releases import Release, numbers

LINES = 10  # of the notes, before they scroll


class UpdatesPage(Page):
    check_asked = Signal()
    version_asked = Signal(object)  # the version whose window to open

    def __init__(self, settings: dict, own: str = ""):
        super().__init__()
        self.title = t("Updates")
        self._own, self._releases = own, []
        self.group(t("New versions"))
        self.row(t("In use"), QLabel(own or t("not installed")))
        self.tell_box = QCheckBox(t("Tell me about new versions"))
        self.tell_box.setChecked(settings["updates"]["tell"])
        self.tell_box.toggled.connect(lambda on: self.changed.emit("updates", "tell", on))
        self.full_row(self.tell_box)
        self.full_row(HelpText(t("Once a day the app asks GitHub which versions there are. It sends nothing about you; GitHub "
                                 "sees your internet address, as any website does. Nothing is downloaded until you click.")))
        self.check_button = QPushButton(t("Check now"))
        self.check_button.clicked.connect(self.check_asked)
        self.row("", self.check_button)
        self.status, self.warning = HelpText(), WarningText()
        self.full_row(self.status)
        self.full_row(self.warning)
        self.group(t("Versions"))
        self.versions, self.open_button = Choice(), QPushButton()
        self.versions.currentIndexChanged.connect(self._show_version)
        self.open_button.clicked.connect(lambda: self.version_asked.emit(self._chosen()))
        self.row(t("Version"), self.versions, self.open_button)
        self.notes = LongText(settings_font("help"), LINES)
        self.full_row(self.notes)
        self.resets = {("updates", "tell"): (t("Tell me about new versions"), self.tell_box)}
        self.check_button.setEnabled(bool(own))
        self.show_versions([])
        self.status.say("" if own else t("Only the installed app can update itself."))

    def _chosen(self) -> Release | None:
        return self._releases[index] if 0 <= (index := self.versions.currentIndex()) < len(self._releases) else None

    def show_versions(self, releases: list[Release]) -> None:
        chosen = self._chosen()
        self._releases = list(releases)
        self.versions.blockSignals(True)
        self.versions.clear()
        for place, release in enumerate(self._releases):
            marks = [day(release)] + [t("newest")] * (place == 0) + [t("in use")] * (release.version == self._own)
            self.versions.addItem(f"{release.version}  ·  {'  ·  '.join(marks)}")
        if not self._releases:
            self.versions.addItem(t("Click Check now to see them"))
        kept = [place for place, release in enumerate(self._releases) if chosen and release.version == chosen.version]
        self.versions.setCurrentIndex(kept[0] if kept else 0)
        self.versions.blockSignals(False)
        self._show_version()

    def _show_version(self, *index) -> None:
        release = self._chosen()
        self.versions.setEnabled(release is not None)
        self.open_button.setVisible(release is not None and bool(self._own) and release.version != self._own)
        self.notes.setVisible(release is not None)
        if release is None:
            return
        self.notes.show_text(news([release]), settings_font("help"))
        if self._own:
            self.open_button.setText(t("Go back...") if numbers(release.version) < numbers(self._own) else t("Install..."))

    def show_checking(self, on: bool) -> None:
        self.check_button.setEnabled(not on)
        if on:
            self.warning.say([])
            self.status.say(t("Checking..."))
        else:
            newest = self._releases[0] if self._releases else None
            self.status.say("" if newest is None else t("A new version is available: {version}. You use {own}. Click Install... below to see what is new. "
                              "Nothing changes until you click Update there.", version=newest.version, own=self._own)
                            if newest.newer_than(self._own) else t("You have the newest version."))

    def show_problem(self, text: str) -> None:
        self.status.say("")
        self.warning.say([text])

    def reflect(self, section: str, key: str, value) -> None:
        if (section, key) == ("updates", "tell"):
            self.tell_box.blockSignals(True)
            self.tell_box.setChecked(value)
            self.tell_box.blockSignals(False)
