"""The ring around the control that the keyboard has reached, the same in every window (usability.md UX10).

It shows once Tab is pressed and goes at the next mouse click, so nobody who
uses the mouse sees it. A light line on a dark one: it stands out on the
settings' dark surface, on the bright buttons and over any program behind the
subtitle window. It is a widget of its own above the control, so no control
changes its size or its look for it.
"""

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QScrollArea, QWidget
from shiboken6 import isValid

from realtime_subtitles.ui import theme, tokens

_TABS = (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
_MOVES = (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide)


class _Ring(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setStyleSheet("background: transparent;")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event) -> None:
        colors, line = theme.settings_colors(), tokens.FOCUS_LINE
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        inset = tokens.FOCUS_LINE
        for color, width in ((colors["text_on_accent"], 2 * line), (colors["text_settings"], line)):
            painter.setPen(QPen(QColor(color), width))
            painter.drawRoundedRect(self.rect().adjusted(inset, inset, -inset, -inset),
                                    tokens.RADII["radius_small"], tokens.RADII["radius_small"])
        painter.end()


class FocusRing(QObject):
    """One for the whole app; it works for as long as it is kept."""

    def __init__(self):
        super().__init__()
        self._app = app = QCoreApplication.instance()
        self._by_keyboard, self._control, self._ring = False, None, None
        app.installEventFilter(self)
        app.focusChanged.connect(self._focus_moved)

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind == QEvent.Type.KeyPress and event.key() in _TABS:
            self._by_keyboard = True
            self._follow(self._app.focusWidget())
        elif kind == QEvent.Type.MouseButtonPress and self._by_keyboard:
            self._by_keyboard = False
            self._follow(None)
        elif self._control is not None and kind in _MOVES and watched is self._control:
            self._place()
        return False

    def _focus_moved(self, old: QWidget | None, new: QWidget | None) -> None:
        self._follow(new)

    def _follow(self, control: QWidget | None) -> None:
        ring, self._ring, self._control = self._ring, None, None
        if ring is not None and isValid(ring):  # else it went with its window
            ring.hide()
            ring.deleteLater()
        if control is None or not self._by_keyboard:
            return
        self._control, self._ring = control, _Ring(_ground(control))
        self._place()

    def _place(self) -> None:
        if not isValid(self._ring):
            return
        ground, out = self._ring.parentWidget(), 2 * tokens.FOCUS_LINE
        corner = self._control.mapTo(ground, self._control.rect().topLeft())
        self._ring.setGeometry(QRect(corner, self._control.size()).adjusted(-out, -out, out, out).intersected(ground.rect()))
        self._ring.setVisible(self._control.isVisible())
        self._ring.raise_()


def _ground(control: QWidget) -> QWidget:
    """What the ring is drawn on: the page that scrolls with the control, else its window."""
    above = control.parentWidget()
    while above is not None and not above.isWindow():
        area = above.parentWidget().parentWidget() if above.parentWidget() else None
        if isinstance(area, QScrollArea) and area.widget() is above:
            return above
        above = above.parentWidget()
    return control.window()
