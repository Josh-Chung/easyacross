"""The speaker button beside a lookup's text, and the Slow switch (docs/read-aloud.md, F3).

The popup and the history window use the same two parts. A button draws one
of four shapes, so its state never rests on color alone (H5): a speaker, three
dots that fill in turn from the click until the first sound, a stop sign while
its text is read, and a crossed-out speaker, gray, where Windows has no voice
for the language. Its name for screen readers and its
tool tip say the same in words.
"""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QWidget

from realtime_subtitles.infra.wording import t
from realtime_subtitles.translation.languages import languages
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.language_menu import language_name
from realtime_subtitles.ui.settings_parts import settings_font

SELECTED, TRANSLATION = "selected", "translation"  # which text of a lookup
SPEAKER, WAIT, STOP, NO_VOICE = "speaker", "wait", "stop", "no voice"  # the shapes


def with_button(text: QWidget, button: QPushButton) -> QHBoxLayout:
    """A text and its button at the end of its first line."""
    row = QHBoxLayout()
    row.setSpacing(theme.layout()["space_settings_row"])
    row.addWidget(text)
    row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
    row.addStretch(1)
    return row


class ReadButton(QPushButton):
    """Hidden until it is given a text. With no ReadAloud (a window shown by itself) it stays hidden."""

    def __init__(self, aloud, which: str):
        super().__init__()
        self._aloud, self._which = aloud, which
        self._key, self._text, self._language = None, "", ""
        side = QFontMetrics(settings_font("body")).height() + 2 * theme.layout()["space_icon_gap"]
        self.setFixedSize(QSize(side, side))
        self._dot, self._dots = 0, QTimer(self, interval=tokens.MOTION_WAIT_MS)
        self._dots.timeout.connect(self._next_dot)
        self.hide()
        if aloud is not None:
            self.clicked.connect(self._clicked)
            aloud.reading_changed.connect(self._refresh)
            aloud.voices_changed.connect(self._refresh)

    def offer(self, key: tuple, text: str, language: str) -> None:
        """The text to read, and the language it is in; hidden where that is not known."""
        self._key, self._text, self._language = key, text, language
        self.setHidden(self._aloud is None or not text or not language)
        self._refresh()

    def withdraw(self) -> None:
        self.offer((), "", "")

    def shape_shown(self) -> str:
        if self._aloud is not None and self._key and self._aloud.is_reading(self._key):
            return WAIT if self._aloud.is_silent(self._key) else STOP
        return SPEAKER if self.isEnabled() else NO_VOICE

    def _clicked(self) -> None:
        self._aloud.toggle(self._key, self._text, self._language)

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._coming_near()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self._coming_near()

    def _coming_near(self) -> None:
        if self._aloud is not None and self._text and self._language:
            self._aloud.coming_near(self._text, self._language)

    def _next_dot(self) -> None:
        self._dot = (self._dot + 1) % 3
        self.update()

    def _refresh(self) -> None:
        if self._aloud is None or not self._language:
            return
        reading, voice = self._aloud.is_reading(self._key), self._aloud.can_read(self._text, self._language)
        self.setEnabled(voice or reading)
        name = t("Read the selected text aloud") if self._which == SELECTED else t("Read the translation aloud")
        if reading:
            name = t("Getting the voice ready. Click to cancel.") if self._aloud.is_silent(self._key) else t("Stop reading")
        reason = "" if voice or reading else t(
            "Windows has no {language} voice. If it offers one, you can add it in Windows Settings: Time & language, "
            "Speech.", language=language_name(self._language) if self._language in languages() else self._language)
        self.setAccessibleName(name)
        self.setAccessibleDescription(reason)
        self.setToolTip(reason or name)
        if self.shape_shown() != WAIT:
            self._dots.stop()
        elif not self._dots.isActive():
            self._dot = 0
            self._dots.start()
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        colors, shape = theme.settings_colors(), self.shape_shown()
        role = "text_help" if shape == NO_VOICE else "text_on_accent" if self.underMouse() else "text_settings"
        color = QColor(colors[role])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        half = QFontMetrics(settings_font("body")).ascent() / 2
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(half, half)  # from here on the shape's own box runs from -1 to 1
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        if shape == STOP:
            painter.drawRect(QRectF(-0.7, -0.7, 1.4, 1.4))
        elif shape == WAIT:
            for number in range(3):
                size = 0.3 if number == self._dot else 0.15
                painter.drawEllipse(QPointF(0.75 * (number - 1), 0), size, size)
        else:
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in (
                (-1, -0.35), (-0.55, -0.35), (0, -0.85), (0, 0.85), (-0.55, 0.35), (-1, 0.35))]))
            pen = QPen(color)
            pen.setWidthF(0.18)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if shape == SPEAKER:  # two waves; a crossed-out speaker has a cross in their place
                for radius in (0.45, 0.85):
                    painter.drawArc(QRectF(0.1 - radius, -radius, 2 * radius, 2 * radius), -50 * 16, 100 * 16)
            else:
                painter.drawLine(QPointF(0.35, -0.35), QPointF(0.95, 0.35))
                painter.drawLine(QPointF(0.35, 0.35), QPointF(0.95, -0.35))
        painter.end()


class SlowSwitch(QCheckBox):
    """Slow: one setting, shown in both windows."""

    def __init__(self, aloud):
        super().__init__(t("Slow", context="reading aloud"))
        self.setFont(settings_font("body"))
        self.setToolTip(t("Read aloud more slowly"))
        self.hide()
        if aloud is not None:
            self.setChecked(aloud.slowly)
            self.clicked.connect(aloud.slowly_asked)
            aloud.slowly_changed.connect(self.setChecked)
