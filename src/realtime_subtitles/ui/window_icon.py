"""The app's icon as the one Windows falls back on.

Each window tells Windows its icon. While a window is too busy to be asked,
as it can be while it opens, the taskbar takes the icon of its
window class instead, and may keep it. Qt gives that class the program's icon
only under a name PyInstaller does not use, so it was Windows' plain picture
of a window. All the app's windows with a title bar share one class.
"""

import ctypes

from PySide6.QtCore import QSize
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QWidget

_BIG, _SMALL = -14, -34  # GCLP_HICON, GCLP_HICONSM (WinUser.h, Windows SDK 10.0.26100.0)
_PIXELS = {_BIG: 32, _SMALL: 16}  # at 100% scaling


def give_class_icon(icon: QIcon) -> None:
    """Once, before the first window shows. The icons are Windows' to use until the app ends."""
    if QGuiApplication.platformName() != "windows":
        return
    set_class = ctypes.WinDLL("user32").SetClassLongPtrW
    set_class.argtypes, set_class.restype = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p], ctypes.c_void_p
    window = QWidget()  # never shown: it makes Qt register the class, which outlives it
    scale = QGuiApplication.primaryScreen().devicePixelRatio()
    for which, pixels in _PIXELS.items():
        side = round(pixels * scale)
        set_class(int(window.winId()), which, icon.pixmap(QSize(side, side), 1.0).toImage().toHICON())
    window.deleteLater()
