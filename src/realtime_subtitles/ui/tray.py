"""The tray icon and its menu (DI4).

The app lives in the tray: the subtitle window can be hidden, and the menu
holds every control -- start or stop the session, each source, one sentence
per line, the presets (#10), show the subtitle window (#7), lock, reset position, the three saving switches (Save lookups: #7), the save folder, the
lookup history (#7), settings, Test my PC and Quit. Each item only tells the app what the user asked; the app answers
with set_state(), so the menu always shows what is true, and showing it
never asks for anything. Clicking the icon brings the window back.
"""

from functools import partial

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.presets_menu import PresetsMenu

APP_NAME = "EasyAcross"
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64)  # the raster sizes Windows asks for, 100% to 400% scaling


def app_mark(size: int) -> QImage:
    """The app's mark, drawn from the default theme: a subtitle pair on the window's ground. The build draws the
    programs' own icon from it too (packaging/make_icon.py)."""
    look = theme.load_look(theme.DEFAULT_THEME)
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(look.surface))
    corner = size * tokens.RADII["radius_small"] / ICON_SIZES[0]
    painter.drawRoundedRect(QRectF(0, 0, size, size), corner, corner)
    bar = size / 8  # the original line: long and bright; the translation beneath: shorter, quieter
    for color, left, top, width in ((look.original, 0.18, 0.40, 0.64), (look.partial, 0.30, 0.60, 0.40)):
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(QRectF(size * left, size * top, size * width, bar), bar / 2, bar / 2)
    painter.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(app_mark(size)))
    return icon


class Tray(QObject):
    """GUI thread only."""

    start_stop = Signal()
    source_toggled = Signal(str, bool)
    window_shown_toggled = Signal(bool)  # Show subtitle window (#7, F7)
    lock_toggled = Signal(bool)
    reset_position = Signal()
    transcript_toggled = Signal(bool)
    audio_toggled = Signal(bool)
    lookups_saving_toggled = Signal(bool)  # Save lookups (#7, F6-F7)
    open_save_folder = Signal()
    screen_lookup = Signal()  # draw a box around text on the screen (docs/screen-lookup.md)
    review_asked = Signal()  # Review, while cards are due (docs/review-reminder.md F3)
    open_lookups = Signal()  # the lookup history window (#7, F5)
    update_asked = Signal()  # while a new version waits (docs/app-updates.md)
    open_settings = Signal()
    test_my_pc = Signal()
    quit = Signal()
    show_window = Signal()
    hold_to_talk_toggled = Signal(bool)
    one_sentence_toggled = Signal(bool)  # Settings Contract row 17
    lighter_toggled = Signal(bool)  # one lighter model for two languages (issue #2, PRD F16); shown only for a heavy mix
    switch_asked = Signal()  # B2: offered only while free translation is paused; opens the switch window
    message_clicked = Signal()  # the user clicked the notice the tray showed last

    def __init__(self):
        super().__init__()
        self.menu = QMenu()
        self._session = self._item(t("Start session"), self.start_stop.emit)
        self._switch_item = self._item(t("Switch translator..."), self.switch_asked.emit)
        self._switch_item.setVisible(False)
        self.menu.addSeparator()
        self._sources = {
            PC_AUDIO: self._switch(t("PC audio"), partial(self.source_toggled.emit, PC_AUDIO)),
            MICROPHONE: self._switch(t("Microphone"), partial(self.source_toggled.emit, MICROPHONE)),
        }
        self._hold_to_talk = self._switch(t("Hold to talk"), self.hold_to_talk_toggled.emit)
        self._one_sentence = self._switch(t("One sentence per line"), self.one_sentence_toggled.emit)
        self._lighter = self._switch(t("Lighter model for two languages"), self.lighter_toggled.emit)
        self._lighter.setVisible(False)
        self.presets_menu = PresetsMenu(self.menu, plain=True)  # issue #10
        self.menu.addMenu(self.presets_menu)
        self.menu.addSeparator()
        self._shown = self._switch(t("Show subtitle window"), self.window_shown_toggled.emit)
        self._lock = self._switch(t("Lock window"), self.lock_toggled.emit)
        self._item(t("Reset position"), self.reset_position.emit)
        self.menu.addSeparator()
        self._transcript = self._switch(t("Save transcript"), self.transcript_toggled.emit)
        self._audio = self._switch(t("Save audio (MP3)"), self.audio_toggled.emit)
        self._lookups_saving = self._switch(t("Save lookups"), self.lookups_saving_toggled.emit)
        self._item(t("Open save folder"), self.open_save_folder.emit)
        self.menu.addSeparator()
        self._item(t("Look up from the screen"), self.screen_lookup.emit)
        self._review = self._item(t("Review"), self.review_asked.emit)
        self._review.setVisible(False)
        self._item(t("Lookups..."), self.open_lookups.emit)
        self._update = self._item("", self.update_asked.emit)
        self._update.setVisible(False)
        self._item(t("Settings..."), self.open_settings.emit)
        self._item(t("Test my PC"), self.test_my_pc.emit)
        self.menu.addSeparator()
        self._item(t("Quit"), self.quit.emit)
        self.icon = QSystemTrayIcon(app_icon(), self)
        self.icon.setToolTip(APP_NAME)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        self.icon.messageClicked.connect(self.message_clicked.emit)

    def _item(self, text: str, asked) -> QAction:
        action = self.menu.addAction(text)
        action.triggered.connect(lambda checked=False: asked())
        return action

    def _switch(self, text: str, asked) -> QAction:
        action = self.menu.addAction(text)
        action.setCheckable(True)
        # the user's click only (setChecked() never triggers); a named parameter, or PySide6 picks
        # the no-argument triggered() and the new state is lost
        action.triggered.connect(lambda checked: asked(checked))
        return action

    def _activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_window.emit()

    def set_paused(self, paused: bool) -> None:
        """While free translation is paused, the menu offers the switch window (B2)."""
        self._switch_item.setVisible(paused)

    def set_hold_to_talk(self, on: bool) -> None:
        self._hold_to_talk.setChecked(on)

    def set_due(self, count: int) -> None:
        """How many cards are due today; with none, the menu has no Review."""
        self._review.setText(t("Review ({count} due)", count=count))
        self._review.setVisible(count > 0)

    def set_update(self, version: str) -> None:
        """The version that waits; with none, the menu has no such line."""
        self._update.setText(t("Update to {version}...", version=version))
        self._update.setVisible(bool(version))

    def set_lighter(self, offered: bool, on: bool) -> None:
        """Offered while the sources that are on make a heavy mix; a locked window takes no clicks, so it is here too."""
        self._lighter.setVisible(offered)
        self._lighter.setChecked(on)

    def set_state(self, running: bool, sources: dict, locked: bool, transcript: bool, audio: bool,
                  one_sentence: bool, lookups: bool, shown: bool) -> None:
        """Show what is true now; tells the app nothing."""
        self._session.setText(t("Stop session") if running else t("Start session"))
        for source, action in self._sources.items():
            action.setChecked(bool(sources.get(source)))
        self._one_sentence.setChecked(one_sentence)
        self._shown.setChecked(shown)
        self._lock.setChecked(locked)
        self._transcript.setChecked(transcript)
        self._audio.setChecked(audio)
        self._lookups_saving.setChecked(lookups)
