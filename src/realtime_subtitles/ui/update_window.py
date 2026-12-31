"""The window for one version: what is new in it, and the click that installs it (docs/app-updates.md F6, F8).

Nothing is downloaded before that click. For an older version, the
window says what may not work, what stays and how to return. The notes are shown as plain text, so nothing in them can load
or open; the one link leads to the version's own page.
"""

from PySide6.QtCore import QDate, QLocale, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton

from realtime_subtitles.app.model_download import megabytes
from realtime_subtitles.infra import wording
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.cards import BEFORE_GOING_BACK
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.button_keys import esc_presses
from realtime_subtitles.ui.long_text import LongText
from realtime_subtitles.ui.settings_parts import HelpText, Page, settings_font, style_sheet
from realtime_subtitles.ui.tray import APP_NAME, app_icon
from realtime_subtitles.updates.releases import Release, whats_new

STEPS = 1000
TITLE_BAR = 32  # Windows 11's, pixels at 100% scaling
LINES, FEWEST = 14, 3  # of the notes, before they scroll: as many as the screen has room for


def screen_height() -> int:
    """What a window may take of the screen, its title bar included."""
    return QGuiApplication.primaryScreen().availableGeometry().height() - 2 * theme.layout()["space_window_margin"]


def day(release: Release) -> str:
    return QLocale().toString(QDate(release.day.year, release.day.month, release.day.day), QLocale.FormatType.ShortFormat)


def news(releases: list[Release]) -> str:
    """What is new in each of these versions; more than one, under its number."""
    chinese, parts = wording.language() != wording.ENGLISH, []
    for release in releases:
        text = whats_new(release.notes, chinese) or whats_new(release.notes, False) or t("This version has no notes.")
        parts.append(f"{release.version}\n{text}" if len(releases) > 1 else text)
    return "\n\n".join(parts)


class UpdateWindow(Page):
    install_asked = Signal(object)
    cancel_asked = Signal()
    skip_asked = Signal(object)
    page_asked = Signal(str)  # the version's page on GitHub

    def __init__(self, own: str):
        super().__init__()
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowIcon(app_icon())
        self.setWindowTitle(t("Update - {app}", app=APP_NAME))
        self.setStyleSheet(style_sheet())
        self._own, self._release, self._working = own, None, False
        self.heading = self.group("")
        self.version, self.in_use, self.size = QLabel(), QLabel(own), QLabel()
        self.row(t("Version"), self.version)
        self.row(t("In use"), self.in_use)
        self.row(t("Download"), self.size)
        self.back_heading = self.group(t("What going back changes"))
        self.going_back = [QLabel() for _ in range(4)]  # one fact on each line, told apart by its label
        for label, fact in zip((t("May not work"), t("Stays"), t("Saved first"), t("Way back")), self.going_back):
            self.row(label, fact)
        self.news_heading = self.group("")
        self.notes = LongText(settings_font("body"), LINES)
        self.notes.label.setTextFormat(Qt.TextFormat.PlainText)
        self.full_row(self.notes)
        self.page_button = QPushButton(t("Open its page on GitHub"))
        self.page_button.clicked.connect(lambda: self.page_asked.emit(self._release.page))
        self.row("", self.page_button)
        self.bar = QProgressBar()
        self.bar.setRange(0, STEPS)
        self.bar.setTextVisible(False)  # the words below say it
        self.full_row(self.bar)
        self.status = HelpText(live=True)
        self.full_row(self.status)
        self.update_button, self.later, self.skip = QPushButton(), QPushButton(), QPushButton(t("Skip this version"))
        self.row("", self.update_button, self.later, self.skip)
        self.update_button.setDefault(True)
        self.explain(self.update_button, self.status)
        self.update_button.clicked.connect(self._start)
        self.later.clicked.connect(self._leave)
        self.skip.clicked.connect(self._skip)
        esc_presses(self, self.later, unless=lambda: self._working)

    def open(self, release: Release, releases: list[Release], offered: bool) -> None:
        """This version, with what is new in each one after the version in use; while one downloads, only brought
        forward. offered: the app told of it by itself, so it can be skipped."""
        if not self._working:
            self._release = release
            self._older = not release.newer_than(self._own)
            between = [one for one in releases if one.newer_than(self._own) and not one.newer_than(release.version)]
            self.version.setText(f"{release.version}  ·  {day(release)}")
            self.size.setText(megabytes(release.size))
            self.notes.show_text(news([release] if self._older else between or [release]), settings_font("body"))
            self._show_going_back()
            self.update_button.setText(t("Go back to {version}", version=release.version) if self._older else t("Update"))
            self.skip.setVisible(offered and not self._older)
            self._show_working(False)
            self.status.say(t("The app closes, and opens again as {version}.", version=release.version) if self._older else
                            t("The app closes, updates itself and opens again. Your settings, keys and saved files stay."))
            (self.later if self._older else self.update_button).setFocus()  # going back changes things: never by one key
            self._fit_notes()
        self.adjustSize()
        self.show()
        self.raise_()
        self.activateWindow()

    def _fit_notes(self) -> None:
        """Fewer lines where the rest leaves less room, so that the buttons are always on the screen. Going back says
        so much itself that its notes may not fit at all: they are on the version's page too."""
        font = settings_font("body")
        for part in (self.news_heading, self.notes):
            self._form.setRowVisible(part, True)
        for lines in range(LINES, FEWEST - 1, -1):
            self.notes.show_text(self.notes.text(), font, lines)
            if self._height() <= screen_height():
                return
        if self._older:
            for part in (self.news_heading, self.notes):
                self._form.setRowVisible(part, False)

    def _height(self) -> int:
        self._form.invalidate()
        self.layout().activate()
        return max(self.sizeHint().height(), self.minimumSizeHint().height()) + TITLE_BAR

    def _show_going_back(self) -> None:
        version, own = self._release.version, self._own
        self.heading.setText(t("Go back to {version}", version=version) if self._older else
                             t("Update to {version}", version=version))
        self.news_heading.setText(t("What was new in {version}", version=version) if self._older else t("What's new"))
        self._form.setRowVisible(self.back_heading, self._older)
        for fact, text in zip(self.going_back, (
                t("Settings and cards that you changed in {own}", own=own), t("Your keys and saved files"),
                t("A copy of your settings, presets and cards, in {folder}",
                                                                       folder=BEFORE_GOING_BACK), t("Update to {own} again at any time", own=own))):
            fact.setText(text)
            self._form.setRowVisible(fact, self._older)

    def _show_working(self, on: bool) -> None:
        self._working = on
        self.bar.setVisible(on)
        self.bar.setValue(0)
        self.update_button.setEnabled(not on)
        self.skip.setEnabled(not on)
        self.later.setText(t("Cancel") if on or self._older else t("Later"))

    def _start(self) -> None:
        self._show_working(True)
        self.status.say(t("Checking the signature..."))
        self.install_asked.emit(self._release)

    def _leave(self) -> None:
        self.cancel_asked.emit() if self._working else self.close()

    def _skip(self) -> None:
        self.skip_asked.emit(self._release)
        self.close()

    def show_progress(self, done: int, total: int) -> None:
        self.bar.setValue(STEPS * done // max(total, 1))
        self.status.say(t("{done} of {total} downloaded", done=megabytes(done), total=megabytes(total)))

    def show_waiting(self, release: Release) -> None:
        self.bar.setValue(STEPS)
        self.status.say(t("Ready. The update starts after you press Stop."))

    def show_stopped(self, problem: str) -> None:
        self._show_working(False)
        self.status.say(problem or t("Stopped. Nothing was changed."))
        self.adjustSize()

    def closeEvent(self, event) -> None:
        if self._working:  # closing stops it, as Cancel does
            self.cancel_asked.emit()
        super().closeEvent(event)
