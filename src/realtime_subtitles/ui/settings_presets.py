"""The settings window's Presets page (issue #10, docs/presets.md F5): save the settings of now under a name, and
update, rename or delete what was saved.

It only asks, and what it shows comes through show_presets(). A name that
cannot be used is refused here, in words. Update and Delete have their
question in the settings window, which knows every setting's name.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from realtime_subtitles.app.presets import NAME_LENGTH, Preset, Shown, name_problem
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.settings_parts import HelpText, Page, WarningText, measure, settings_font


def _name_width() -> int:
    return measure() // 2


class _NameField(QLineEdit):
    left = Signal()  # Esc

    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setAccessibleName(t("Preset name"))
        self.setMaxLength(NAME_LENGTH)
        self.setFont(settings_font("body"))
        self.setFixedWidth(_name_width())

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.left.emit()
        else:
            super().keyPressEvent(event)


class PresetRow(QStackedWidget):
    """One preset: its name with Update, Rename and Delete, or, while it is renamed, a field with Save and Cancel."""

    update_asked = Signal()
    delete_asked = Signal()
    renamed = Signal(str)
    left = Signal()  # Cancel or Esc: the name stays

    def __init__(self, preset: Preset):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)  # a tall page keeps the rows together
        self.preset = preset
        self.name = QLabel(QFontMetrics(settings_font("body")).elidedText(preset.name, Qt.TextElideMode.ElideRight, _name_width()))
        self.name.setTextFormat(Qt.TextFormat.PlainText)
        self.name.setToolTip(preset.name if self.name.text() != preset.name else "")
        self.name.setFixedWidth(_name_width())
        self.update_button, self.rename_button, self.delete_button = (
            QPushButton(t("Update")), QPushButton(t("Rename")), QPushButton(t("Delete")))
        self.field = _NameField(preset.name)
        self.save_button, self.cancel_button = QPushButton(t("Save")), QPushButton(t("Cancel"))
        self.addWidget(self._line(self.name, self.update_button, self.rename_button, self.delete_button))
        self.addWidget(self._line(self.field, self.save_button, self.cancel_button))
        self.update_button.clicked.connect(lambda: self.update_asked.emit())
        self.delete_button.clicked.connect(lambda: self.delete_asked.emit())
        self.rename_button.clicked.connect(self._rename)
        for asks in (self.save_button.clicked, self.field.returnPressed):
            asks.connect(lambda *_: self.renamed.emit(self.field.text()))
        for leaves in (self.cancel_button.clicked, self.field.left):
            leaves.connect(lambda *_: self.leave())

    @staticmethod
    def _line(*widgets: QWidget) -> QWidget:
        holder = QWidget()
        line = QHBoxLayout(holder)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(theme.layout()["space_settings_row"])
        for widget in widgets:
            widget.setFont(settings_font("body"))
            line.addWidget(widget)
        line.addStretch(1)
        return holder

    def _rename(self) -> None:
        self.setCurrentIndex(1)
        self.field.selectAll()
        self.field.setFocus()

    def leave(self) -> None:
        self.field.setText(self.preset.name)
        self.setCurrentIndex(0)
        self.left.emit()


class PresetsPage(Page):
    save_asked = Signal(str)
    update_asked = Signal(object)  # a Preset
    delete_asked = Signal(object)
    rename_asked = Signal(str, str)  # the name now, and the new one

    @property
    def title(self) -> str:
        return t("Presets")

    def __init__(self):
        super().__init__()
        self._shown = Shown()
        self.group(t("Save a new preset"))
        self.name_field, self.save_button = _NameField(), QPushButton(t("Save as preset"))
        self.name_field.setPlaceholderText(t("Name, such as French film"))
        self.full_row(PresetRow._line(self.name_field, self.save_button))
        self.save_problem = WarningText()
        self.full_row(self.save_problem)
        self.full_row(HelpText(t("A preset keeps the settings as they are now: the languages, the sources, One sentence per "
                                 "line, and how the subtitles look. It never changes the translator, what is saved, your "
                                 "keys or your hotkeys.")))
        self.group(t("Your presets"))
        self.rows: list[PresetRow] = []
        holder = QWidget()
        self._list = QVBoxLayout(holder)
        self._list.setContentsMargins(0, 0, 0, 0)
        self._list.setSpacing(self._space["space_settings_row"])
        self.full_row(holder)
        self.rename_problem = WarningText()
        self.full_row(self.rename_problem)
        self.list_help = HelpText()
        self.full_row(self.list_help)
        self.name_field.textChanged.connect(self._typed)
        for asks in (self.save_button.clicked, self.name_field.returnPressed):
            asks.connect(lambda *_: self._save())
        self._typed()
        self._say_help()

    def _names(self) -> list[str]:
        return [preset.name for preset in self._shown.presets]

    def _typed(self) -> None:
        self.save_button.setEnabled(bool(self.name_field.text().strip()))
        self.save_problem.say([])

    def _save(self) -> None:
        name = self.name_field.text().strip()
        if not name:
            return
        if problem := name_problem(name, self._names()):
            self.save_problem.say([problem])
            return
        self.save_asked.emit(name)

    def _renamed(self, row: PresetRow, new: str) -> None:
        problem = name_problem(new, self._names(), renamed=row.preset.name)
        self.rename_problem.say([problem] if problem else [])
        if problem:
            return
        if new.strip() == row.preset.name:
            row.leave()
        else:
            self.rename_asked.emit(row.preset.name, new.strip())

    def show_presets(self, shown: Shown) -> None:
        """The presets as they are kept. A name being typed stays, unless the presets themselves changed."""
        before, self._shown = self._shown, shown
        if shown.presets != before.presets:
            if self.name_field.text().strip() in {*self._names()} - {preset.name for preset in before.presets}:
                self.name_field.clear()  # it is saved
            self.rename_problem.say([])
            self._fill()
        for row in self.rows:
            row.update_button.setEnabled(row.preset.name not in shown.now)
        self._say_help()

    def _fill(self) -> None:
        for row in self.rows:
            self._list.removeWidget(row)
            row.hide()
            row.deleteLater()
        self.rows = [PresetRow(preset) for preset in self._shown.presets]
        for row in self.rows:
            row.update_asked.connect(lambda row=row: self.update_asked.emit(row.preset))
            row.delete_asked.connect(lambda row=row: self.delete_asked.emit(row.preset))
            row.left.connect(lambda: self.rename_problem.say([]))
            row.renamed.connect(lambda new, row=row: self._renamed(row, new))
            self._list.addWidget(row)

    def _say_help(self) -> None:
        self.list_help.say(t("Pick one with the Presets button on the subtitle window, or in the tray menu. Update puts the "
                             "settings of now into that preset. Update and Delete ask first.") if self.rows
                           else t("No presets yet."))
