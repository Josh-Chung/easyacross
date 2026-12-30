"""The Updates page: is there a newer version, whether to look for one, and every version there is
(docs/app-updates.md F7).

The state comes first, as the page's heading, with the one button that acts on
it right below: what a check found and what to do about it are never apart.
"""

from PySide6.QtCore import QLocale, QTime, Signal
from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui.long_text import LongText
from realtime_subtitles.ui.settings_parts import Choice, HelpText, Page, WarningText, settings_font
from realtime_subtitles.ui.tray import APP_NAME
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
        self.state = self.group("")
        self.detail, self.warning = HelpText(), WarningText()
        self.full_row(self.detail)
        self.full_row(self.warning)
        self.update_button, self.check_button = QPushButton(), QPushButton(t("Check now"))
        self.update_button.setDefault(True)
        self.update_button.clicked.connect(lambda: self.version_asked.emit(self._newer()))
        self.check_button.clicked.connect(self.check_asked)
        self._checked = ""  # when, in this run
        self.full_row(self._side_by_side([self.update_button, self.check_button]))
        self.group(t("Daily check"))
        self.tell_box = QCheckBox(t("Tell me about new versions"))
        self.tell_box.setChecked(settings["updates"]["tell"])
        self.tell_box.toggled.connect(lambda on: self.changed.emit("updates", "tell", on))
        self.full_row(self.tell_box)
        self.full_row(HelpText(t("Once a day the app asks GitHub which versions there are. It sends nothing about you; GitHub "
                                 "sees your internet address, as any website does. Nothing is downloaded until you click.")))
        self.group(t("All versions"))
        self.versions, self.open_button = Choice(), QPushButton()
        self.versions.currentIndexChanged.connect(self._show_version)
        self.open_button.clicked.connect(lambda: self.version_asked.emit(self._chosen()))
        self.row(t("Version"), self.versions, self.open_button)
        self.notes = LongText(settings_font("help"), LINES)
        self.full_row(self.notes)
        self.resets = {("updates", "tell"): (t("Tell me about new versions"), self.tell_box)}
        self.check_button.setEnabled(bool(own))
        self.show_versions([])

    def _newer(self) -> Release | None:
        newest = self._releases[0] if self._own and self._releases else None
        return newest if newest and newest.newer_than(self._own) else None

    def _show_state(self) -> None:
        newer = self._newer()
        self.update_button.setVisible(newer is not None)
        used = [t("You use {own}.", own=self._own), self._checked]
        if not self._own:
            self.state.setText(t("not installed").capitalize())
            self.detail.say(t("Only the installed app can update itself."))
        elif newer:
            self.state.setText(t("Update available: {version}", version=newer.version))
            self.update_button.setText(t("Update to {version}...", version=newer.version))
            self.detail.say(" ".join([used[0], t("You see what is new first, and then decide.")]))
        else:
            self.state.setText(t("You have the newest version") if self._checked else APP_NAME)
            self.detail.say(" ".join(filter(None, used)))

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
        wanted = chosen.version if chosen else self._own
        kept = [place for place, release in enumerate(self._releases) if release.version == wanted]
        self.versions.setCurrentIndex(kept[0] if kept else 0)
        self.versions.blockSignals(False)
        self._show_version()
        self._show_state()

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
        self.check_button.setText(t("Checking...") if on else t("Check now"))
        if on:
            self.warning.say([])
        else:
            self._checked = t("Checked at {time}.", time=QLocale().toString(QTime.currentTime(), QLocale.FormatType.ShortFormat))
            self._show_state()

    def show_problem(self, text: str) -> None:
        """The last check failed: what was known stays, and nothing says that it was checked."""
        self._checked = ""
        self._show_state()
        self.warning.say([text])

    def reflect(self, section: str, key: str, value) -> None:
        if (section, key) == ("updates", "tell"):
            self.tell_box.blockSignals(True)
            self.tell_box.setChecked(value)
            self.tell_box.blockSignals(False)
