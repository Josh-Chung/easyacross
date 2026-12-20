"""The subtitle window's buttons: Start and Stop, then the PC and Mic switches (DI1, issue #1).

They show what the app tells them and ask for what is clicked; when they
show at all is the window's decision (subtitle_window.py). A button that can
be clicked deepens one step under the mouse, while the pointer stays an
arrow, as Windows advises (issue #3).
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme, tokens

HAIRLINE = 1.0  # the smallest renderable line: tag borders and icon strokes (T1: not a decision)


class WindowControls(QWidget):
    """One row of buttons, as wide as they need. Used from the GUI thread only."""

    start_requested = Signal()
    stop_requested = Signal()
    source_toggled = Signal(str, bool)  # a click on PC or Mic: the source and the state asked for (issue #1)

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

    def set_look(self, look: theme.Look, font: QFont) -> None:
        """The theme's colors and the labels' font, on the live buttons (DI2)."""
        colors = theme.settings_colors()
        radius, space = tokens.RADII["radius_small"], self._space
        disabled = QColor(look.disabled_surface)
        disabled.setAlphaF(max(look.background_opacity, tokens.OPACITY_BACKGROUND_RANGE[0]))  # as see-through as its panel
        off = QColor(look.surface)  # a source switched off: the panel's own fill, as see-through as it (issue #1)
        off.setAlphaF(disabled.alphaF())
        self.setStyleSheet(
            f"QPushButton {{ background: {colors['accent_control']}; color: {colors['text_on_accent']}; border: none;"
            f" border-radius: {radius}px; padding: {space['space_icon_gap']}px {space['space_pair_gap']}px; }}"
            f" QPushButton:hover {{ background: {colors['accent_control_hover']}; }}"  # clickable shows by color; the arrow stays
            f" QPushButton:disabled {{ background: {disabled.name(QColor.NameFormat.HexArgb)}; color: {look.disabled_text}; }}"
            # PC and Mic: on is filled like Start; off is outlined like a line's tag, so it reads without color (H5);
            # the outline is always there, so a switch never changes the button's size
            f' QPushButton[switch="true"] {{ border: {HAIRLINE:g}px solid transparent; }}'
            f' QPushButton[switch="true"]:!checked {{ background: {off.name(QColor.NameFormat.HexArgb)}; color: {look.mark};'
            f" border-color: {look.mark}; }}"
            f' QPushButton[switch="true"]:!checked:hover {{ color: {look.original}; border-color: {look.original}; }}')
        for button in (self.start_button, self.stop_button, *self.source_buttons.values()):
            button.setFont(font)
        self.adjustSize()

    def set_sources(self, sources: dict) -> None:
        """Each source's state as the app has it: shown on PC and Mic without a click going back (issue #1)."""
        for source, button in self.source_buttons.items():
            button.setChecked(bool(sources.get(source)))

    def set_running(self, running: bool) -> None:
        """Only the button that applies is enabled (SE3)."""
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
