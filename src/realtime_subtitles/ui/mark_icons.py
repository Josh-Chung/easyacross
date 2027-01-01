"""The status marks' icons: a small shape per kind, so a mark is told apart without its color (H5)."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from realtime_subtitles.ui.subtitle_model import (
    HEARING_YOU, KEY_REJECTED_MARK, RECORDING, SAVING, SOURCE_OFF, STREAM_STOPPED, STREAM_TROUBLE, TRANSLATION_PAUSED,
)


def draw_icon(painter: QPainter, kind: str, box: QRectF, color: QColor, width: float, outlined: bool = False) -> None:
    """outlined: the wider stroke behind it, in Outline only."""
    filled = kind in (RECORDING, STREAM_STOPPED, TRANSLATION_PAUSED)
    pen = QPen(color, width)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen if outlined or not filled else Qt.PenStyle.NoPen)
    painter.setBrush(color if filled else Qt.BrushStyle.NoBrush)
    middle = box.center()
    if kind == RECORDING:  # a dot
        painter.drawEllipse(box)
    elif kind == STREAM_STOPPED:  # a stop square
        painter.drawRect(box)
    elif kind == TRANSLATION_PAUSED:  # two bars
        bar = box.width() / 3
        painter.drawRect(QRectF(box.left(), box.top(), bar, box.height()))
        painter.drawRect(QRectF(box.right() - bar, box.top(), bar, box.height()))
    elif kind == SAVING:  # an arrow down
        painter.drawLine(QPointF(middle.x(), box.top()), QPointF(middle.x(), box.bottom()))
        painter.drawLine(QPointF(box.left(), middle.y()), QPointF(middle.x(), box.bottom()))
        painter.drawLine(QPointF(box.right(), middle.y()), QPointF(middle.x(), box.bottom()))
    elif kind == STREAM_TROUBLE:  # a warning triangle
        painter.drawPolygon([QPointF(middle.x(), box.top()), box.bottomRight(), box.bottomLeft()])
    elif kind == KEY_REJECTED_MARK:  # a cross
        painter.drawLine(box.topLeft(), box.bottomRight())
        painter.drawLine(box.topRight(), box.bottomLeft())
    elif kind == HEARING_YOU:  # a ring around a dot: open, for now
        painter.drawEllipse(box)
        painter.setBrush(color)
        painter.drawEllipse(middle, box.width() / 5, box.height() / 5)
    elif kind == SOURCE_OFF:  # a ring with a slash: switched off on purpose
        painter.drawEllipse(box)
        slant = box.width() * (1 - 0.5 ** 0.5) / 2  # where the slash meets the ring, at 45 degrees
        painter.drawLine(QPointF(box.left() + slant, box.top() + slant), QPointF(box.right() - slant, box.bottom() - slant))
