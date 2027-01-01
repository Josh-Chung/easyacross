"""The subtitle window's buttons: Start and Stop, the PC and Mic switches (DI1, issue #1), and the languages (issue #2).

The language button names the language lines go into, and opens the menu
where every language is chosen (language_menu.py). Lighter shows only while
two languages run on two large models, or could: on, one lighter model hears
both (PRD F16). Presets opens the user's presets (issue #10); a window too
narrow for that button has them at the top of the language menu.

They show what the app tells them and ask for what is clicked; when they
show at all is the window's decision (subtitle_window.py). A button that can
be clicked deepens one step under the mouse, while the pointer stays an
arrow, as Windows advises (issue #3).
"""

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.language_menu import LanguageMenu, language_name
from realtime_subtitles.ui.presets_menu import PresetsMenu

HAIRLINE = 1.0  # the smallest renderable line: tag borders and icon strokes (T1: not a decision)


class WindowControls(QWidget):
    """One row of buttons, as wide as they need. Used from the GUI thread only."""

    start_requested = Signal()
    stop_requested = Signal()
    source_toggled = Signal(str, bool)  # a click on PC or Mic: the source and the state asked for (issue #1)
    language_chosen = Signal(str, str)  # a choice in the language menu: a source or translate_into, and the language
    all_languages_asked = Signal()
    lighter_toggled = Signal(bool)  # a click on Lighter: whether one lighter model is to hear both languages

    def __init__(self, source_labels: dict[str, str], parent: QWidget):
        super().__init__(parent)
        self._space = theme.layout()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(self._space["space_mark_gap"])
        self.start_button, self.stop_button = QPushButton(t("Start"), self), QPushButton(t("Stop"), self)
        for button, signal in ((self.start_button, self.start_requested), (self.stop_button, self.stop_requested)):
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.clicked.connect(signal.emit)
            row.addWidget(button)
        row.addSpacing(self._space["space_pair_gap"])  # two groups: the session, then its sources (H2)
        self.source_buttons = {source: QPushButton(label, self) for source, label in source_labels.items()}
        for source, button in self.source_buttons.items():
            button.setCheckable(True)  # checked: the source is on
            button.setProperty("switch", True)
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.clicked.connect(lambda on, source=source: self.source_toggled.emit(source, on))
            row.addWidget(button)
        row.addSpacing(self._space["space_pair_gap"])  # a third group: the languages
        self.menu = LanguageMenu(self)
        self.menu.chosen.connect(self.language_chosen)
        self.menu.all_asked.connect(self.all_languages_asked)
        self.language_button = QPushButton(self)
        self.language_button.clicked.connect(lambda: self.menu.popup(self._below(self.language_button)))
        self.presets_menu = PresetsMenu(self)
        self.presets_button = QPushButton(f"{t('Presets')}  ▾", self)
        self.presets_button.clicked.connect(lambda: self.presets_menu.popup(self._below(self.presets_button)))
        self._presets_in_menu = self.menu.put_first(self.presets_menu)
        self._into = ""  # the language button's words
        self._room: int | None = None  # how wide the row may be; not known yet
        self.lighter_button = QPushButton(t("Lighter"), self)
        self.lighter_button.setCheckable(True)
        self.lighter_button.setProperty("switch", True)
        self.lighter_button.setToolTip(t("One lighter model hears both languages: more mistakes, but it needs less memory."))
        self.lighter_button.clicked.connect(lambda on: self.lighter_toggled.emit(on))
        self.lighter_button.hide()
        # what each is for: a tooltip, and what a screen reader says after the name, as at Hide
        self.start_button.setToolTip(t("Start showing subtitles"))
        self.stop_button.setToolTip(t("Stop the subtitles. The last lines stay in the window."))
        purposes = {PC_AUDIO: t("Subtitles for what this PC plays"), MICROPHONE: t("Subtitles for what you say")}
        for source, button in self.source_buttons.items():
            button.setToolTip(purposes[source])
        self.presets_button.setToolTip(t("Use settings you saved together, or save the ones of now"))
        self.presets_button.setAccessibleName(t("Presets"))  # without its arrow
        self.language_button.setAccessibleDescription(t("Choose the languages"))
        for button in (self.language_button, self.presets_button, self.lighter_button):
            button.setCursor(Qt.CursorShape.ArrowCursor)
            row.addWidget(button)

    def _below(self, button: QPushButton) -> QPoint:
        return button.mapToGlobal(QPoint(0, button.height() + self._space["space_icon_gap"]))

    def set_look(self, look: theme.Look, font: QFont) -> None:
        """The theme's colors and the labels' font, on the live buttons (DI2)."""
        colors = theme.settings_colors()
        radius, space = tokens.RADII["radius_small"], self._space
        disabled = QColor(look.disabled_surface)
        disabled.setAlphaF(max(look.background_opacity, tokens.OPACITY_BACKGROUND_RANGE[0]))  # as see-through as its panel
        off = QColor(look.surface)  # a source switched off: the panel's own fill, as see-through as it (issue #1)
        off.setAlphaF(disabled.alphaF())
        self.setStyleSheet(
            f"QPushButton {{ background: {colors['accent_control']}; color: {colors['text_on_accent']}; border: none; outline: none;"
            f" border-radius: {radius}px; padding: {space['space_icon_gap']}px {space['space_pair_gap']}px; }}"
            f" QPushButton:hover {{ background: {colors['accent_control_hover']}; }}"  # clickable shows by color; the arrow stays
            f" QPushButton:disabled {{ background: {disabled.name(QColor.NameFormat.HexArgb)}; color: {look.disabled_text}; }}"
            # PC and Mic: on is filled like Start; off is outlined like a line's tag, so it reads without color (H5);
            # the outline is always there, so a switch never changes the button's size
            f' QPushButton[switch="true"] {{ border: {HAIRLINE:g}px solid transparent; }}'
            f' QPushButton[switch="true"]:!checked {{ background: {off.name(QColor.NameFormat.HexArgb)}; color: {look.mark};'
            f" border-color: {look.mark}; }}"
            f' QPushButton[switch="true"]:!checked:hover {{ color: {look.original}; border-color: {look.original}; }}')
        for button in (self.start_button, self.stop_button, *self.source_buttons.values(), self.language_button,
                       self.presets_button, self.lighter_button):
            button.setFont(font)
        self._fit()

    def fit(self, room: int) -> None:
        """The window is this wide inside."""
        self._room = room
        self._fit()

    def _fit(self) -> None:
        """The Presets button shows where the whole row has room; elsewhere its list is in the language menu. With too
        little room even so, the language button goes without the language's name, which its menu shows."""
        self.presets_button.show()
        self.language_button.setText(self._into)
        fits = self._has_room()
        self.presets_button.setVisible(fits)
        if not self._has_room():
            self.language_button.setText("→  ▾")
        for entry in self._presets_in_menu:
            entry.setVisible(not fits)
        self.adjustSize()

    def _has_room(self) -> bool:
        return self._room is None or self.layout().sizeHint().width() <= self._room

    def set_sources(self, sources: dict) -> None:
        """Each source's state as the app has it: shown on PC and Mic without a click going back (issue #1)."""
        for source, button in self.source_buttons.items():
            button.setChecked(bool(sources.get(source)))

    def set_languages(self, spoken: dict[str, str], into: str) -> None:
        """What each source speaks and the language lines go into, as the app has them."""
        self.menu.show_choices(spoken, into)
        self._into = f"→ {language_name(into)}  ▾"
        words = t("Translate into: {language}", language=language_name(into))
        self.language_button.setToolTip(words)
        self.language_button.setAccessibleName(words)  # its own words may be an arrow alone
        self._fit()

    def set_lighter(self, offered: bool, on: bool) -> None:
        """Whether Lighter shows, and whether it is on."""
        self.lighter_button.setVisible(offered)
        self.lighter_button.setChecked(on)
        self._fit()

    def set_running(self, running: bool) -> None:
        """Only the button that applies is enabled (SE3)."""
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
