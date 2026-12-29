"""The star beside a lookup: a starred one is a card to learn (docs/lookup-study.md F3).

The popup and the lookups window use the same one. An outline when off and
filled when on, so its state never rests on color alone (H5); its name and
its tool tip say the same in words. A star is kept on the disk, so while
Save lookups is off a click only asks (needs_saving); the window it is in
puts the question, and only a yes there turns saving on (B1).
"""

import math

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QPushButton

from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.history import Lookup
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.settings_parts import settings_font

_INNER = 0.45  # how far in the star's inner corners sit
STAR = [(math.sin(corner * math.pi / 5) * size, -math.cos(corner * math.pi / 5) * size)
        for corner in range(10) for size in [_INNER if corner % 2 else 1.0]]


def why_saving() -> str:
    """The question's words, in both windows."""
    return t("A starred lookup is kept on this PC, so it needs Save lookups, which also adds each lookup to a daily file.")


class StarButton(QPushButton):
    """Hidden until it is given a lookup. With no LookupStudy (a window shown by itself) it stays hidden."""

    needs_saving = Signal(object)  # the lookup to star, once the user says yes

    def __init__(self, study):
        super().__init__()
        self._study, self._lookup, self._on = study, None, False
        side = QFontMetrics(settings_font("body")).height() + 2 * theme.layout()["space_icon_gap"]
        self.setFixedSize(QSize(side, side))
        self.hide()
        if study is not None:
            self.clicked.connect(self._clicked)
            study.cards_changed.connect(self._refresh)

    def offer(self, lookup: Lookup | None) -> None:
        """The lookup it stars; None: hidden."""
        self._lookup = lookup
        self.setHidden(self._study is None or lookup is None)
        self._refresh()

    def is_on(self) -> bool:
        return self._on

    def _clicked(self) -> None:
        if self._study.saving:
            self._study.toggle(self._lookup)
        else:
            self.needs_saving.emit(self._lookup)

    def _refresh(self) -> None:
        self._on = self._study is not None and self._lookup is not None and self._study.starred(self._lookup)
        name = t("Take the star away") if self._on else t("Star it, to learn it")
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        color = QColor(theme.settings_colors()["text_on_accent" if self.underMouse() else "text_settings"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        half = QFontMetrics(settings_font("body")).ascent() / 2
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(half, half)  # from here on the star's own box runs from -1 to 1
        pen = QPen(color)
        pen.setWidthF(0.18)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(color if self._on else Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in STAR]))
        painter.end()
