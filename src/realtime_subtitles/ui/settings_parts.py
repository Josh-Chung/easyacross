"""The settings window's shared parts: its look, its three text styles, and the rows every page is built from.

One dark, warm look whatever the subtitle theme (Cinema Ink, MEMORY.md),
drawn only from the settings roles in themes/settings.toml. Three text
styles (H4): a heading, the body, and help text. Rows stay on one left edge
(H3); a group's rows sit closer than the groups do (H2). A warning is said in
words, starting with "Warning:", never by color alone (H5).
"""

import threading
from html import escape
from typing import Callable

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPolygonF
from PySide6.QtWidgets import (
    QAbstractButton, QCheckBox, QComboBox, QCompleter, QFontComboBox, QFormLayout, QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit,
    QPushButton, QSpinBox, QStyle,
    QStyleOptionComboBox, QStyleOptionSpinBox, QVBoxLayout, QWidget,
)

from realtime_subtitles.infra import wording
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import text_size, theme, tokens
from realtime_subtitles.ui.spoken import Announcer

HAIRLINE = 1  # the thinnest line a screen draws: control borders and swatch edges (T1: not a decision)
JOBS = {"heading": ("size_heading", "weight_bold"), "body": ("size_body", "weight_regular"),
        "help": ("size_help", "weight_regular"),
        # a card in review, read like a subtitle (docs/lookup-study.md F5): its text, its translation, and a long one of either
        "card": ("size_original", "weight_regular"), "card_translation": ("size_translation", "weight_regular"),
        "card_long": ("size_heading", "weight_regular")}


def settings_font(job: str) -> QFont:
    """The font for one of the three text styles, heading, body or help, or for a card in review."""
    size, weight = JOBS[job]
    font = QFont()
    traditional = [tokens.FONT_TRADITIONAL] if wording.language() == wording.TRADITIONAL else []
    font.setFamilies([*traditional, tokens.FONT_FAMILY, tokens.FONT_FALLBACK, *tokens.FONT_SCRIPTS])
    font.setPointSize(tokens.TYPE_SIZES[size] + text_size.added_points())
    font.setWeight(QFont.Weight(tokens.WEIGHTS[weight]))
    return font


def measure() -> int:
    """The widest a block of settings text grows before it wraps (H4)."""
    return tokens.MEASURE_CHARACTERS * QFontMetrics(settings_font("body")).averageCharWidth()


def style_sheet() -> str:
    """The whole window's look, from the settings roles. The arrows are painted by the controls below."""
    c, space, radius = theme.settings_colors(), theme.layout(), tokens.RADII["radius_small"]
    pad, gap, wide = space["space_icon_gap"], space["space_settings_row"], space["space_settings_padding"]
    tick = QFontMetrics(settings_font("body")).ascent()  # a checkbox as tall as the text beside it
    control = f"background: {c['surface_control']}; color: {c['text_settings']}; border: none; border-radius: {radius}px;"
    return (
        f"QWidget {{ background: {c['surface_settings']}; color: {c['text_settings']}; }}"
        f" QComboBox, QSpinBox, QLineEdit, QPlainTextEdit {{ {control} padding: {pad}px {gap}px; }}"
        f" QComboBox::drop-down {{ border: none; width: {wide}px; }}"
        f" QComboBox QAbstractItemView {{ background: {c['surface_control']}; color: {c['text_settings']}; outline: 0;"
        f" selection-background-color: {c['accent_control']}; selection-color: {c['text_on_accent']}; }}"
        f" QSpinBox {{ padding-right: {wide + gap}px; }}"
        f" QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: border; width: {wide}px; border: none;"
        f" background: transparent; }}"
        f" QSpinBox::up-button {{ subcontrol-position: top right; }}"
        f" QSpinBox::down-button {{ subcontrol-position: bottom right; }}"
        f" QPushButton {{ {control} padding: {pad}px {gap}px; }}"
        f" QPushButton:hover {{ background: {c['accent_control']}; color: {c['text_on_accent']}; }}"
        f" QPushButton:default {{ background: {c['accent_control']}; color: {c['text_on_accent']}; }}"  # a question's safe answer
        f" QPushButton:default:hover {{ background: {c['accent_control_hover']}; }}"
        f" QPushButton:default:disabled {{ background: {c['surface_control']}; }}"
        f" QPushButton:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: {c['text_help']}; }}"
        f" QCheckBox:disabled, QLabel:disabled {{ color: {c['text_help']}; }}"
        f" QPushButton, QCheckBox, QSlider {{ outline: none; }}"  # ui/focus_ring.py shows where the keyboard is
        f" QCheckBox {{ spacing: {gap}px; min-height: {tokens.TARGET_MIN}px; }}"
        f" QSlider {{ min-height: {tokens.TARGET_MIN}px; }}"
        f" QCheckBox::indicator {{ width: {tick}px; height: {tick}px; border-radius: {radius}px;"
        f" border: {HAIRLINE}px solid {c['text_help']}; background: {c['surface_control']}; }}"
        f" QCheckBox::indicator:checked {{ background: {c['accent_control']}; border-color: {c['accent_control']}; }}"
        f" QCheckBox::indicator:disabled {{ border-color: {c['surface_control']}; }}"
        f" QCheckBox::indicator:checked:disabled {{ background: {c['text_help']}; border-color: {c['text_help']}; }}"
        f" QListWidget {{ background: {c['surface_settings']}; border: none; outline: 0; }}"
        f" QListWidget::item {{ color: {c['text_help']}; padding: {gap}px {wide}px; border-radius: {radius}px; }}"
        f" QListWidget::item:selected {{ background: {c['surface_control']}; color: {c['text_settings']}; }}"
        f" QSlider::groove:horizontal {{ background: {c['surface_control']}; height: {pad}px; border-radius: {pad // 2}px; }}"
        f" QSlider::handle:horizontal {{ background: {c['accent_control']}; width: {wide}px;"
        f" margin: -{pad}px 0; border-radius: {gap}px; }}"
        f" QSlider::handle:horizontal:disabled {{ background: {c['surface_control']}; }}"
        f" QProgressBar {{ background: {c['surface_control']}; border: none; border-radius: {radius}px;"
        f" max-height: {gap}px; }}"
        f" QProgressBar::chunk {{ background: {c['accent_control']}; border-radius: {radius}px; }}"
        f" QScrollArea {{ border: none; }}"
        f" QScrollBar:vertical {{ background: {c['surface_settings']}; width: {gap}px; margin: 0; }}"
        f" QScrollBar::handle:vertical {{ background: {c['surface_control']}; border-radius: {pad}px;"
        f" min-height: {space['space_settings_section']}px; }}"
        f" QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}"
        f" QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}"
    )


def start_thread(work) -> None:
    """Work too long for a window's own thread; it may only emit signals."""
    threading.Thread(target=work, name="window-work", daemon=True).start()


def paint_arrow(widget: QWidget, area, up: bool, enabled: bool) -> None:
    """A small triangle in the middle of area: the style sheet draws none once a control's box is styled."""
    colors, half = theme.settings_colors(), theme.layout()["space_icon_gap"]
    x, y = area.center().x() + 0.5, area.center().y() + 0.5
    tip, base = (y - half / 2, y + half / 2) if up else (y + half / 2, y - half / 2)
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colors["text_settings" if enabled else "text_help"]))
    painter.drawPolygon(QPolygonF([QPointF(x - half, base), QPointF(x + half, base), QPointF(x, tip)]))
    painter.end()


class _ComboArrow:
    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        area = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxArrow, self)
        paint_arrow(self, area, up=False, enabled=self.isEnabled())


class Choice(_ComboArrow, QComboBox):
    """A drop-down list in the settings look. The mouse wheel scrolls the page, and never changes the choice."""

    def wheelEvent(self, event) -> None:
        event.ignore()


class _Typed:
    """A control with a field inside it, where a screen reader may go: the field says the control's words too."""

    def setAccessibleName(self, words: str) -> None:
        super().setAccessibleName(words)
        self.lineEdit().setAccessibleName(words)

    def setAccessibleDescription(self, words: str) -> None:
        super().setAccessibleDescription(words)
        self.lineEdit().setAccessibleDescription(words)


class SearchChoice(_Typed, Choice):
    """A long list: typing part of a name finds it. Words that match nothing go back to the choice that holds."""

    def __init__(self):
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer().popup().setStyleSheet(style_sheet())
        self.lineEdit().editingFinished.connect(lambda: self.setEditText(self.itemText(self.currentIndex())))

    def sizeHint(self) -> QSize:
        """Room for the line edit's own margins too, which Qt leaves out: the longest name began cut off."""
        size, words = super().sizeHint(), QFontMetrics(self.font())
        hint = self.lineEdit().placeholderText()
        longest = max((words.horizontalAdvance(self.itemText(i)) for i in range(self.count())), default=0)
        size.setWidth(size.width() + max(0, words.horizontalAdvance(hint) - longest))  # Qt leaves the hint out too
        return size + QSize(2 * theme.layout()["space_settings_row"], 0)


class FontChoice(_Typed, _ComboArrow, QFontComboBox):
    """The font list in the settings look."""


class HotkeyField(_Typed, QKeySequenceEdit):
    """A field that takes the keys pressed in it."""

    def lineEdit(self) -> QLineEdit:
        return self.findChild(QLineEdit)


class Number(QSpinBox):
    """A number with up and down arrows in the settings look; an arrow at its limit is dimmed."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        option = QStyleOptionSpinBox()
        self.initStyleOption(option)
        for part, up, room in ((QStyle.SubControl.SC_SpinBoxUp, True, self.value() < self.maximum()),
                               (QStyle.SubControl.SC_SpinBoxDown, False, self.value() > self.minimum())):
            area = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, option, part, self)
            paint_arrow(self, area, up, self.isEnabled() and room)


def centered(*buttons: QPushButton) -> QHBoxLayout:
    """Buttons that end a page or a question, in the middle: they belong to all of it, not to one row (Josh, #9)."""
    line = QHBoxLayout()
    line.setSpacing(theme.layout()["space_settings_row"])
    line.addStretch(1)
    for button in buttons:
        button.setFont(settings_font("body"))
        line.addWidget(button)
    line.addStretch(1)
    return line


def _rich(text: str, bold_lead: str = "") -> str:
    height = round(tokens.LINE_HEIGHTS["line_settings"] * 100)
    lead = f"<b>{escape(bold_lead)}</b> " if bold_lead else ""
    return f'<p style="line-height:{height}%">{lead}{escape(text)}</p>'


class HelpText(QLabel):
    """Help beside a setting, in the help style, wrapped at the measure. live: news, announced as it changes."""

    said = Signal()

    def __init__(self, text: str = "", parent=None, live: bool = False):
        super().__init__(parent)
        self.words, self._announcer = "", Announcer(self) if live else None
        self.setFont(settings_font("help"))
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setFixedWidth(measure())  # its height is then known: wrapped text is never clipped
        self.setStyleSheet(f"color: {theme.settings_colors()['text_help']};")
        self.say(text)

    def say(self, text: str) -> None:
        """Shown with text; hidden when there is nothing to say."""
        self.say_lines([text] if text else [])

    def say_lines(self, lines: list[str]) -> None:
        """Shown with one paragraph per line; hidden when there are none."""
        self.setText("".join(_rich(line) for line in lines))
        self.setMinimumHeight(0)  # the last text's: Qt never measures the new one shorter than it
        # a layout short of room scrolls; it never clips. Empty, Qt's answer is -1, which it refuses (and says so)
        self.setMinimumHeight(self.heightForWidth(self.width()) if lines else 0)
        self.setHidden(not lines)
        self.words = " ".join(lines)
        self.said.emit()
        if self._announcer:
            self._announcer.say([self.words])


class WarningText(QLabel):
    """A warning, in words: hidden while there is none, and announced when it appears."""

    said = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.words, self._announcer = "", Announcer(self)
        self.setFont(settings_font("body"))
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setFixedWidth(measure())  # its height is then known: wrapped text is never clipped
        self.say([])

    def say(self, problems: list[str]) -> None:
        lead = self._lead()
        self.setText("".join(_rich(problem, lead) for problem in problems))
        self.setMinimumHeight(0)  # as in HelpText
        self.setMinimumHeight(self.heightForWidth(self.width()) if problems else 0)
        self.setHidden(not problems)
        self.words = " ".join(f"{lead} {problem}" for problem in problems)
        self.said.emit()
        self._announcer.say([self.words])

    def _lead(self) -> str:
        return t("Warning:")


class NoticeText(WarningText):
    """What a change just made does, where nothing is wrong: it stands out from the help around it as a warning does."""

    def _lead(self) -> str:
        return t("Note:")


class Page(QWidget):
    """One page of settings: a title, then groups of rows. Says each change as (section, key, value)."""

    changed = Signal(str, str, object)
    title = ""

    def __init__(self):
        super().__init__()
        # what Restore defaults puts back (#9): each setting's name here, and its control or a function giving its words
        self.resets: dict[tuple[str, str], tuple[str, QWidget | Callable[[object], str]]] = {}
        self._control: QWidget | None = None  # the last one added: the help beneath it is its own
        self._explained: dict[QWidget, tuple[str, list]] = {}  # its own description, and the texts that explain it
        space = theme.layout()
        self._space = space
        column = QVBoxLayout(self)
        column.setContentsMargins(*[space["space_settings_padding"]] * 4)
        column.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._form = QFormLayout()  # one per page: every label shares one column, every field one edge (H3)
        self._form.setHorizontalSpacing(space["space_settings_section"])
        self._form.setVerticalSpacing(space["space_settings_row"])
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        column.addLayout(self._form)

    def group(self, title: str) -> QLabel:
        """A heading; the rows after it belong to it, closer to each other than to the next group (H2)."""
        heading = QLabel(title)
        heading.setFont(settings_font("heading"))
        if self._form.rowCount():
            heading.setContentsMargins(0, self._space["space_settings_section"] - self._space["space_settings_row"], 0, 0)
        self._form.addRow(heading)
        self._control = None
        return heading

    def purpose(self, control: QWidget, words: str) -> None:
        """What it is for, where its name is one word: a tooltip, and what a screen reader says after the name. Said
        before the control gets its row."""
        control.setToolTip(words)
        control.setAccessibleDescription(words)

    def row(self, label: str, *widgets: QWidget) -> None:
        """A labeled row; several widgets sit side by side."""
        for widget in widgets:  # a screen reader says the label with the control; a button has its own words
            if label and not widget.accessibleName():
                if isinstance(widget, QAbstractButton):
                    widget.setAccessibleDescription(widget.accessibleDescription() or label)
                elif not isinstance(widget, QLabel):
                    widget.setAccessibleName(label)
        self._form.addRow(self._label(label), self._side_by_side(widgets))
        self._control = widgets[0] if not isinstance(widgets[0], QLabel) else None

    def full_row(self, widget: QWidget) -> None:
        """A row as wide as the page: a checkbox, help text, a warning."""
        self._form.addRow(widget)
        self._fonts(widget)
        if isinstance(widget, (HelpText, WarningText)):
            if self._control is not None:
                self.explain(self._control, widget)
        else:
            self._control = widget if isinstance(widget, QAbstractButton) else None

    def explain(self, control: QWidget, text: "HelpText | WarningText") -> None:
        """A screen reader says this text, as it is at the time, after the control's name; others may join it."""
        own, texts = self._explained.setdefault(control, (control.accessibleDescription(), []))
        texts.append(text)

        def describe() -> None:
            words = [one.words for one in texts if one.words]
            control.setAccessibleDescription(" ".join([own if own.endswith((".", "。")) else f"{own}."] * bool(own) + words) if words else own)

        text.said.connect(describe)
        describe()

    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(settings_font("body"))
        return label

    def _side_by_side(self, widgets) -> QWidget:
        if len(widgets) == 1:
            self._fonts(widgets[0])
            return widgets[0]
        holder = QWidget()
        line = QHBoxLayout(holder)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(self._space["space_settings_row"])
        for widget in widgets:
            self._fonts(widget)
            line.addWidget(widget)
        line.addStretch(1)
        return holder

    @staticmethod
    def _fonts(widget: QWidget) -> None:
        if not isinstance(widget, (HelpText, WarningText)):
            widget.setFont(settings_font("body"))

    def end_with_defaults(self, help_text: str, *others: QPushButton) -> None:
        """The page's last group: Restore defaults, and any button beside it."""
        self.group(t("Defaults"))
        help_label = HelpText(help_text)
        self.full_row(help_label)
        self.restore_button = QPushButton(t("Restore defaults"))
        self.explain(self.restore_button, help_label)
        self.layout().addLayout(centered(self.restore_button, *others))

    def words(self, name: tuple[str, str], value) -> str:
        """A setting's value as this page shows it."""
        shown = self.resets[name][1]
        if isinstance(shown, QCheckBox):
            return t("On") if value else t("Off")
        if isinstance(shown, QComboBox):
            return shown.itemText(shown.findData(value)) if shown.findData(value) >= 0 else str(value)
        return shown(value)

    def reflect(self, section: str, key: str, value) -> None:
        """A change made elsewhere (the tray): show it without saying it back."""

    def set_running(self, running: bool) -> None:
        """A session started or stopped: settings that wait for the next Start say so."""
