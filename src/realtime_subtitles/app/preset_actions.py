"""What the user does with presets (issue #10, docs/presets.md F3): the lists and the Settings page ask here.

Picking one, or going back, changes settings through the controller, so each
takes effect as a click on its control would. After every change of a setting
or a preset, shown says what the lists should show now.
"""

from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from realtime_subtitles.app.presets import SETTINGS, Presets, Shown, Values, changes
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.infra.wording import t


class PresetActions(QObject):
    """Lives on the GUI thread."""

    shown = Signal(object)  # a presets.Shown

    def __init__(self, presets: Presets, controller):
        super().__init__()
        self._presets, self._controller = presets, controller
        self._soon = QTimer(self, singleShot=True, interval=0)  # a preset changes many settings: the lists follow once
        self._soon.timeout.connect(self.show)
        controller.setting_changed.connect(lambda section, key, value: self._soon.start() if (section, key) in SETTINGS else None)

    def show(self) -> None:
        self.shown.emit(self.state())

    def state(self) -> Shown:
        return self._presets.shown(self._controller.settings)

    def pick(self, name: str) -> None:
        preset = self._presets.find(name)
        if preset is None:
            return
        before = {section: dict(values) for section, values in self._controller.settings.items()}
        if self._change(changes(self._controller.settings, preset.values), preset.values):
            self._presets.picked(preset.values, before, self._controller.settings)
        self.show()

    def back(self) -> None:
        wanted = self._presets.back(self._controller.settings)
        if wanted and self._change(wanted, wanted):
            self._presets.went_back()
        self.show()

    def _change(self, changed: Values, asked: Values) -> bool:
        if not self._controller.change_settings(changed, asked):
            return False
        log_event("preset_applied")
        return True

    def save(self, name: str) -> None:
        self._keep(lambda: self._presets.save(name, self._controller.settings))

    def update(self, name: str) -> None:
        self._keep(lambda: self._presets.update(name, self._controller.settings))

    def rename(self, name: str, new: str) -> None:
        self._keep(lambda: self._presets.rename(name, new))

    def delete(self, name: str) -> None:
        self._keep(lambda: self._presets.delete(name))

    def _keep(self, write: Callable[[], None]) -> None:
        try:
            write()
        except OSError as error:
            self._controller.message.emit(t("Presets could not be saved: {error}", error=error.strerror or error))
        self.show()
