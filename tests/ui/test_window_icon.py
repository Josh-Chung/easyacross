"""The icon Windows falls back on while a window is too busy to tell its own (ui/window_icon.py)."""

import ctypes

import pytest
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QWidget

from realtime_subtitles.ui.tray import app_icon, app_mark
from realtime_subtitles.ui.window_icon import give_class_icon


@pytest.mark.parametrize("which", [-14, -34])  # the big one, the small one
def test_a_new_window_s_class_has_the_app_s_icon(qapp, which):
    if QGuiApplication.platformName() != "windows":
        pytest.skip("only Windows has window classes")
    give_class_icon(app_icon())
    get_class = ctypes.WinDLL("user32").GetClassLongPtrW
    get_class.argtypes, get_class.restype = [ctypes.c_void_p, ctypes.c_int], ctypes.c_void_p
    window = QWidget()
    icon = QImage.fromHICON(get_class(int(window.winId()), which))
    side, mark = icon.width(), app_mark(icon.width())
    for x, y in ((side // 2, side // 4), (side // 2, round(side * 0.46)), (side // 2, round(side * 0.66))):
        near = zip(icon.pixelColor(x, y).getRgb(), mark.pixelColor(x, y).getRgb())
        assert all(abs(one - other) < 40 for one, other in near)  # the ground and both bars
    window.deleteLater()
