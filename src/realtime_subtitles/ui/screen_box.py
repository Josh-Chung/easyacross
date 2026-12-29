"""Freeze and drag (docs/screen-lookup.md F1): a box is drawn on a still picture of the screen.

Each screen is captured once, and a window as large as it shows that picture,
veiled; what the dragged box holds is shown clear. Letting go hands on that
part, in the screen's own pixels, whatever the display scale. Esc, a
right-click, a click without a drag and another program coming to the front
cancel. The pictures stay in memory and go with the windows; a program that
hides its window from capture is empty in them, and is left so.
"""

from typing import Callable

import numpy as np
from PySide6.QtCore import QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.settings_parts import HAIRLINE, settings_font

SMALLEST = 8  # screen pixels: a smaller box is a click, not a drag


def pixels_of(image: QImage) -> np.ndarray:
    """The picture's rows of blue-green-red pixels, as their own copy: Qt's are freed with the picture."""
    image = image.convertToFormat(QImage.Format.Format_BGR888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 3].reshape(image.height(), image.width(), 3).copy()


def in_pixels(box: QRect, shown: tuple[int, int], picture: tuple[int, int]) -> QRect:
    """A box on a window of this size, in the pixels of the picture it shows."""
    across, down = picture[0] / shown[0], picture[1] / shown[1]
    left, top = round(box.x() * across), round(box.y() * down)
    right, bottom = round((box.x() + box.width()) * across), round((box.y() + box.height()) * down)
    return QRect(left, top, right - left, bottom - top).intersected(QRect(0, 0, *picture))


class _Still(QWidget):
    """One screen's picture, and the box being drawn on it."""

    picked = Signal(object, object)  # the box's picture, a QImage, and its place on the screen, a QRect
    cancelled = Signal()

    def __init__(self, picture: QPixmap, place: QRect):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(t("Draw a box around the text"))
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(place)
        self._picture = picture
        self._from: QPoint | None = None
        self.box = QRect()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._from = event.position().toPoint()
            self.box = QRect()
        else:
            self.cancelled.emit()

    def mouseMoveEvent(self, event) -> None:
        if self._from is not None:
            to = event.position().toPoint()
            self.box = QRect(min(self._from.x(), to.x()), min(self._from.y(), to.y()),
                             abs(to.x() - self._from.x()), abs(to.y() - self._from.y())).intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._from is None:
            return
        self._from = None
        part = in_pixels(self.box, (self.width(), self.height()), (self._picture.width(), self._picture.height()))
        if min(part.width(), part.height()) < SMALLEST:
            self.cancelled.emit()
        else:
            self.picked.emit(self._picture.toImage().copy(part), self.box.translated(self.geometry().topLeft()))

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()

    def closeEvent(self, event) -> None:  # Alt+F4
        super().closeEvent(event)
        self.cancelled.emit()

    def paintEvent(self, event) -> None:
        colors, space = theme.settings_colors(), theme.layout()
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self._picture)
        veil = QColor(colors["screen_veil"])
        veil.setAlphaF(tokens.OPACITY_VEIL)
        painter.fillRect(self.rect(), veil)
        if not self.box.isEmpty():
            painter.drawPixmap(self.box, self._picture,
                               in_pixels(self.box, (self.width(), self.height()),
                                         (self._picture.width(), self._picture.height())))
            painter.setPen(QPen(QColor(colors["accent_control"]), 2 * HAIRLINE))
            painter.drawRect(self.box)
        elif self._from is None:
            self._help(painter, colors, space)

    def _help(self, painter: QPainter, colors: dict, space: dict) -> None:
        """One line at the top, until the drag begins: it would cover text."""
        painter.setFont(settings_font("heading"))
        words = t("Draw a box around the text. Esc cancels.")
        inset = space["space_settings_padding"]
        size = painter.fontMetrics().size(0, words)
        plate = QRect(0, 0, size.width() + 2 * inset, size.height() + 2 * inset)
        plate.moveCenter(QPoint(self.width() // 2, inset + plate.height() // 2 + inset))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors["surface_settings"]))
        painter.drawRoundedRect(plate, tokens.RADII["radius_panel"], tokens.RADII["radius_panel"])
        painter.setPen(QColor(colors["text_settings"]))
        painter.drawText(plate, Qt.AlignmentFlag.AlignCenter, words)


def capture_screens() -> list[tuple[QPixmap, QRect]]:
    """Every screen's picture, in its own pixels, and where the screen is."""
    return [(screen.grabWindow(0), screen.geometry()) for screen in QGuiApplication.screens()]


class ScreenBox(QObject):
    """open() freezes the screens; picked or cancelled comes once for each."""

    picked = Signal(object, object)  # the box's pixels, as lookup/screen_reader.py takes them, and its place, a QRect
    cancelled = Signal()

    def __init__(self, capture: Callable[[], list[tuple[QPixmap, QRect]]] = capture_screens):
        super().__init__()
        self._capture = capture
        self.stills: list[_Still] = []
        QGuiApplication.instance().applicationStateChanged.connect(self._state_changed)

    def open(self) -> None:
        if self.stills:
            return
        self.stills = [_Still(picture, place) for picture, place in self._capture()]
        for still in self.stills:
            still.picked.connect(self._picked)
            still.cancelled.connect(self.cancel)
            still.show()
            still.raise_()
        under = next((still for still in self.stills if still.geometry().contains(QCursor.pos())), None)
        if under or self.stills:
            (under or self.stills[0]).activateWindow()  # for Esc

    def cancel(self) -> None:
        if self.stills:
            self._close()
            self.cancelled.emit()

    def _picked(self, image: QImage, place: QRect) -> None:
        if self.stills:
            self._close()
            self.picked.emit(pixels_of(image), place)

    def _close(self) -> None:
        stills, self.stills = self.stills, []  # first: closing a still says cancelled
        for still in stills:
            still.close()

    def _state_changed(self, state) -> None:
        if state == Qt.ApplicationState.ApplicationInactive:  # another program came to the front
            self.cancel()
