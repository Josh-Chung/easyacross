"""The subtitle window's language menu, and the languages' names as every window shows them (issue #2, PRD F7).

Three lists: what the PC audio speaks, what the microphone speaks, and the
language the lines go into. The last holds the languages the app can hear,
both kinds of Chinese and the one in use; every other one is a step further,
in Settings. The menu only asks: the app answers through show_choices(), so
it always shows what holds.
"""

from functools import partial

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QMenu, QWidget

from realtime_subtitles.infra import wording
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.languages import CHINESE, CHINESE_TRADITIONAL, languages
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.settings_parts import HAIRLINE, settings_font

TRANSLATE_INTO = "translate_into"  # the setting's name, beside the two sources'


def language_name(code: str) -> str:
    """A language lines go into, in the interface's language."""
    return languages()[code].name(wording.language())


def spoken_name(spoken: str) -> str:
    """What a source speaks. A speech model hears a language wherever it is spoken, so no country is named."""
    if spoken in (EN_ZH, DETECT):
        return {EN_ZH: t("English and Chinese"), DETECT: t("Detect automatically")}[spoken]
    return language_name(spoken).split(" (")[0]


def spoken_codes() -> list[str]:
    """The single languages a source can be told, in the order of their English names."""
    heard = models.spoken_languages()
    return [code for code in languages() if code in heard]


def detect_note() -> str:
    return t("Choosing the language is more accurate.")


def menu_style() -> str:
    c, space, radius = theme.settings_colors(), theme.layout(), tokens.RADII["radius_small"]
    pad, gap, wide = space["space_icon_gap"], space["space_settings_row"], space["space_settings_section"]
    return (
        f"QMenu {{ background: {c['surface_settings']}; color: {c['text_settings']};"
        f" border: {HAIRLINE}px solid {c['surface_control']}; padding: {pad}px; }}"
        f" QMenu::item {{ padding: {pad}px {wide}px {pad}px {gap}px; border-radius: {radius}px; }}"
        f" QMenu::item:selected {{ background: {c['accent_control']}; color: {c['text_on_accent']}; }}"
        f" QMenu::item:disabled {{ background: transparent; color: {c['text_help']}; }}"
        f" QMenu::icon {{ padding-left: {gap}px; }}"
        f" QMenu::separator {{ height: {HAIRLINE}px; background: {c['surface_control']}; margin: {pad}px {gap}px; }}"
    )


def tick(ratio: float) -> QIcon:
    """The mark of the choice in use; drawn, since the system's own is too faint on this ground."""
    colors, size = theme.settings_colors(), QFontMetrics(settings_font("body")).ascent()
    icon = QIcon()
    for mode, role in ((QIcon.Mode.Normal, "accent_control"), (QIcon.Mode.Active, "text_on_accent")):
        pixmap = QPixmap(round(size * ratio), round(size * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(colors[role]), 2 * HAIRLINE, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPolyline(QPolygonF([QPointF(size * x, size * y) for x, y in ((0.15, 0.55), (0.4, 0.8), (0.85, 0.25))]))
        painter.end()
        icon.addPixmap(pixmap, mode)
    return icon


class LanguageMenu(QMenu):
    """GUI thread only."""

    chosen = Signal(str, str)  # a source or TRANSLATE_INTO, and the choice asked for
    all_asked = Signal()  # All languages...: the settings page that lists them

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setStyleSheet(menu_style())
        self.setFont(settings_font("body"))
        self.lists = {key: self.addMenu("") for key in (PC_AUDIO, MICROPHONE)}
        self.addSeparator()
        self.lists[TRANSLATE_INTO] = self.addMenu("")
        for menu in self.lists.values():
            menu.setFont(self.font())
        self._shown = None

    def put_first(self, menu: QMenu) -> list:
        """Another menu above the languages; answers with its entry and the line under it, to show or hide."""
        first = self.actions()[0]
        return [self.insertMenu(first, menu), self.insertSeparator(first)]

    def show_choices(self, spoken: dict[str, str], into: str) -> None:
        """What each source speaks, and the language lines go into, as they hold now."""
        if self._shown == (spoken, into):
            return  # an open menu is not emptied under the mouse
        self._shown = (dict(spoken), into)
        self.lists[PC_AUDIO].setTitle(t("PC audio: {language}", language=spoken_name(spoken[PC_AUDIO])))
        self.lists[MICROPHONE].setTitle(t("Microphone: {language}", language=spoken_name(spoken[MICROPHONE])))
        self.lists[TRANSLATE_INTO].setTitle(t("Translate into: {language}", language=language_name(into)))
        for source in (PC_AUDIO, MICROPHONE):
            self._fill_spoken(source, spoken[source])
        offered = {*models.spoken_languages(), CHINESE, CHINESE_TRADITIONAL, into}
        menu = self.lists[TRANSLATE_INTO]
        menu.clear()
        for code in languages():
            if code in offered:
                self._add(menu, TRANSLATE_INTO, code, language_name(code), code == into)
        menu.addSeparator()
        menu.addAction(t("All languages...")).triggered.connect(lambda checked=False: self.all_asked.emit())

    def _fill_spoken(self, source: str, now: str) -> None:
        menu = self.lists[source]
        menu.clear()
        for choice in (EN_ZH, DETECT):
            self._add(menu, source, choice, spoken_name(choice), choice == now)
        note = menu.addAction(detect_note())
        note.setEnabled(False)
        note.setFont(settings_font("help"))
        menu.addSeparator()
        for code in spoken_codes():
            self._add(menu, source, code, spoken_name(code), code == now)

    def _add(self, menu: QMenu, key: str, value: str, text: str, now: bool) -> None:
        action = menu.addAction(text)
        action.setData(value)
        if now:
            action.setIcon(tick(self.devicePixelRatioF()))
            action.setIconVisibleInMenu(True)
        action.triggered.connect(partial(self._ask, key, value))

    def _ask(self, key: str, value: str, checked: bool = False) -> None:
        self.chosen.emit(key, value)
