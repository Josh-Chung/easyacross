"""Enter presses the button that the keyboard is on, in every window, as in other Windows programs.

Qt does so only in a dialog; elsewhere only Space works. A held key presses
once: Enter that opened a window never answers it as well.
"""

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QPushButton, QWidget

_ENTER = (Qt.Key.Key_Return, Qt.Key.Key_Enter)


class EnterPresses(QObject):
    """One for the whole app; it works for as long as it is kept."""

    def __init__(self):
        super().__init__()
        QCoreApplication.instance().installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        if event.type() != QEvent.Type.KeyPress or event.key() not in _ENTER or not isinstance(watched, QPushButton):
            return False
        if event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            return False
        if not event.isAutoRepeat():
            watched.click()
        return True


def esc_presses(window: QWidget, button: QPushButton, unless=lambda: False) -> None:
    """Esc answers window as button does; not while unless() says that work would be lost."""
    QShortcut(QKeySequence(Qt.Key.Key_Escape), window).activated.connect(
        lambda: None if unless() or not button.isVisible() else button.click())
