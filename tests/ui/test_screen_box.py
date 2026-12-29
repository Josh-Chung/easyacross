"""Freeze and drag (docs/screen-lookup.md F1)."""

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtTest import QTest

from realtime_subtitles.ui.screen_box import ScreenBox, in_pixels, pixels_of

MARK = QRect(60, 40, 80, 30)  # where the stand-in screens hold a mark, in window pixels


def screen(place: QRect, scale: float, mark: str) -> tuple[QPixmap, QRect]:
    """A stand-in screen at this display scale, white but for its mark."""
    picture = QPixmap(round(place.width() * scale), round(place.height() * scale))
    picture.fill(QColor("white"))
    painter = QPainter(picture)
    painter.fillRect(QRect(*(round(side * scale) for side in MARK.getRect())), QColor(mark))
    painter.end()
    return picture, place


@pytest.fixture
def make(qapp):
    made = []

    def make(*screens):
        box = ScreenBox(lambda: list(screens))
        box.got, box.places, box.cancels = [], [], []
        box.picked.connect(lambda picture, place: (box.got.append(picture), box.places.append(place)))
        box.cancelled.connect(lambda: box.cancels.append(True))
        made.append(box)
        box.open()
        return box

    yield make
    for box in made:
        box.cancel()


def drag(still, start: QPoint, end: QPoint) -> None:
    QTest.mousePress(still, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(still, end)
    QTest.mouseRelease(still, Qt.MouseButton.LeftButton, pos=end)


@pytest.mark.parametrize("scale", [1.0, 1.5, 2.0])
@pytest.mark.parametrize("backwards", [False, True])
def test_the_box_is_cut_from_the_right_screen_in_its_own_pixels(make, scale, backwards):
    box = make(screen(QRect(0, 0, 300, 200), 1.0, "red"), screen(QRect(300, 0, 300, 200), scale, "blue"))
    corners = (MARK.topLeft(), MARK.topLeft() + QPoint(MARK.width(), MARK.height()))
    drag(box.stills[1], *(reversed(corners) if backwards else corners))
    [picture] = box.got
    assert picture.shape == (round(30 * scale), round(80 * scale), 3)
    assert (picture == (255, 0, 0)).all()  # blue, green, red: all of it the second screen's mark
    assert box.places == [MARK.translated(300, 0)]  # on the second screen, for the popup to stay beside
    assert box.stills == [] and box.cancels == []


def test_esc_a_right_click_and_a_click_without_a_drag_cancel(make):
    ways = [lambda still: QTest.keyClick(still, Qt.Key.Key_Escape),
            lambda still: QTest.mouseClick(still, Qt.MouseButton.RightButton, pos=QPoint(20, 20)),
            lambda still: QTest.mouseClick(still, Qt.MouseButton.LeftButton, pos=QPoint(20, 20)),
            lambda still: drag(still, QPoint(20, 20), QPoint(25, 90)),  # 5 pixels wide
            lambda still: still.close()]
    for cancel in ways:
        box = make(screen(QRect(0, 0, 300, 200), 1.0, "red"), screen(QRect(300, 0, 300, 200), 1.0, "blue"))
        cancel(box.stills[0])
        assert box.got == [] and box.cancels == [True] and box.stills == []


def test_another_program_in_front_cancels(make):
    box = make(screen(QRect(0, 0, 300, 200), 1.0, "red"))
    box._state_changed(Qt.ApplicationState.ApplicationInactive)
    assert box.cancels == [True] and box.stills == []


def test_a_second_press_while_the_screen_is_frozen_changes_nothing(make):
    box = make(screen(QRect(0, 0, 300, 200), 1.0, "red"))
    [still] = box.stills
    box.open()
    assert box.stills == [still] and box.cancels == []


def test_the_screen_is_veiled_and_the_box_shows_it_clear(make):
    box = make(screen(QRect(0, 0, 300, 200), 1.0, "red"))
    [still] = box.stills
    QTest.mousePress(still, Qt.MouseButton.LeftButton, pos=QPoint(50, 30))
    QTest.mouseMove(still, QPoint(160, 90))
    seen = still.grab().toImage()
    ratio = seen.width() / still.width()
    at = lambda x, y: seen.pixelColor(round(x * ratio), round(y * ratio)).getRgb()[:3]
    assert at(100, 55) == (255, 0, 0) and at(155, 85) == (255, 255, 255)
    assert max(at(250, 150)) < 160
    still.box = QRect()


def test_a_box_past_the_edge_is_cut_at_it():
    assert in_pixels(QRect(290, 190, 50, 50), (300, 200), (450, 300)) == QRect(435, 285, 15, 15)


def test_the_pixels_outlive_the_picture():
    image = QImage(7, 3, QImage.Format.Format_RGB32)  # an odd width: rows are padded
    image.fill(QColor(10, 20, 30))
    pixels = pixels_of(image)
    del image
    assert pixels.shape == (3, 7, 3) and pixels.flags.owndata and (pixels == np.array([30, 20, 10])).all()
