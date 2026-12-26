"""The list of presets (issue #10, docs/presets.md F4): under the subtitle window's button, or in its language menu
when the window is narrow, and in the tray menu.

It only asks: what it shows comes through show_presets(), so the mark always
stands at the presets that hold what the settings are now.
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QMenu, QWidget

from realtime_subtitles.app.presets import Shown
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui.language_menu import menu_style, tick
from realtime_subtitles.ui.settings_parts import settings_font


class PresetsMenu(QMenu):
    """GUI thread only."""

    picked = Signal(str)  # a preset's name
    back_asked = Signal()
    edit_asked = Signal()  # the Settings page that saves and changes them

    def __init__(self, parent: QWidget | None = None, plain: bool = False):
        """plain: the system's own look, as the rest of the tray menu."""
        super().__init__(t("Presets"), parent)
        self._plain = plain
        if not plain:
            self.setStyleSheet(menu_style())
            self.setFont(settings_font("body"))
        self._shown: Shown | None = None
        self.show_presets(Shown())

    def show_presets(self, shown: Shown) -> None:
        if shown == self._shown:
            return  # an open menu is not emptied under the mouse
        self._shown = shown
        self.clear()
        for preset in shown.presets:
            action = self._add(preset.name.replace("&", "&&"), lambda name=preset.name: self.picked.emit(name))
            holds = preset.name in shown.now
            if self._plain:
                action.setCheckable(True)
                action.setChecked(holds)
            elif holds:
                action.setIcon(tick(self.devicePixelRatioF()))
                action.setIconVisibleInMenu(True)
        if shown.presets:
            self.addSeparator()
        if shown.back:
            self._add(t("Back to previous settings"), self.back_asked.emit)
        self._add(t("Save or edit presets..."), self.edit_asked.emit)

    def _add(self, text: str, asked):
        action = self.addAction(text)
        action.triggered.connect(lambda checked=False: self._ask(action, asked))
        return action

    def _ask(self, action, asked) -> None:
        if action.isCheckable():
            action.setChecked(not action.isChecked())  # the click's own mark: only show_presets() says what holds
        asked()
