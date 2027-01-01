"""Larger text in the app's windows, as far as they fit the screen (ui/text_size.py)."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLabel, QPushButton, QWidget

from realtime_subtitles.infra import wording
from realtime_subtitles.ui import text_size, tokens, update_window
from realtime_subtitles.ui.settings_parts import settings_font
from realtime_subtitles.ui.update_window import UpdateWindow
from tests.ui.test_update_window import NEW, RELEASES
from tests.ui.test_usability import WINDOWS

TITLE_BAR = update_window.TITLE_BAR
HUGE = (10_000, 10_000)
SMALLEST_SCREEN = [960, 560]  # with text at its usual size


@pytest.fixture(autouse=True)
def usual_size_again(qapp):
    language = wording.language()
    yield
    text_size.follow(1.0, HUGE)
    wording.use(language)


def sizes():
    return {job: settings_font(job).pointSize() for job in ("heading", "body", "help", "card")}


def test_every_text_grows_by_as_much_as_the_body_so_large_text_grows_less():
    text_size.follow(1.0, HUGE)
    assert sizes() == {"heading": 14, "body": 10, "help": 9, "card": 22}
    text_size.follow(2.0, HUGE)
    assert sizes() == {"heading": 24, "body": 20, "help": 19, "card": 32}


def test_it_grows_only_as_far_as_the_largest_window_fits_the_screen():
    wide, high = tokens.LARGEST_WINDOW
    text_size.follow(2.25, (int(wide * 1.5), HUGE[1]))
    assert sizes()["body"] == 15 or sizes()["body"] == 14  # whole points, never one too many
    text_size.follow(2.25, (HUGE[0], int(high * 1.2)))
    assert sizes()["body"] in (11, 12)
    text_size.follow(2.25, (400, 300))
    assert sizes()["body"] == 10  # never smaller than usual


def test_the_smallest_screen_decides():
    screens = [SimpleNamespace(availableGeometry=lambda size=size: QRect(0, 0, *size)) for size in ((1920, 1032), (1080, 1872))]
    assert text_size.smallest_room(screens) == (1080, 1032)


def going_back(qapp):
    made, long = UpdateWindow("0.8.0"), replace(NEW, notes="## What's new\n" + "\n".join(["- One more thing to read."] * 40))
    made.open(long, RELEASES, offered=False)
    assert made.notes.scrolls() or not made.notes.isVisible()
    yield "going back", made


def cut(window) -> list[str]:
    """Words that do not fit their own control."""
    wrong = []
    for one in window.findChildren(QWidget):
        if not one.isVisible() or not isinstance(one, (QPushButton, QCheckBox, QComboBox, QLabel)):
            continue
        if isinstance(one, QLabel) and one.wordWrap():
            if one.text() and one.height() < one.heightForWidth(one.width()) - 1:
                wrong.append(one.text())
        elif one.width() < one.sizeHint().width() - 1 or one.height() < one.sizeHint().height() - 1:
            wrong.append(f"{type(one).__name__} {one.sizeHint().toTuple()} in {one.size().toTuple()}")
    return wrong


@pytest.mark.parametrize("language", ["en", "zh_Hans", "zh_Hant"])
@pytest.mark.parametrize("larger", [1.0, 1.1, 2.25])
def test_every_window_fits_the_smallest_screen_that_allows_this_size(qapp, monkeypatch, language, larger):
    wording.use(language)
    room = [int(side * larger) for side in tokens.LARGEST_WINDOW] if larger > 1 else SMALLEST_SCREEN
    text_size.follow(larger, room)
    monkeypatch.setattr(update_window, "screen_height", lambda: room[1])
    wrong = []
    for build in (*(make for name, make in WINDOWS.items() if name != "subtitles"), going_back):
        for place, made in build(qapp):
            QApplication.processEvents()
            made.move(made.screen().availableGeometry().topLeft())  # one larger than this PC's screen may open across
            made.resize(made.geometry().size().expandedTo(made.minimumSizeHint()))  # two of them, and Windows shrinks it there
            QApplication.processEvents()
            need = made.minimumSizeHint().expandedTo(made.minimumSize())
            if need.width() > room[0] or need.height() + TITLE_BAR > room[1]:
                wrong.append(f"{place} needs {need.toTuple()} of {room}")
            wrong += [f"{place}: {words}" for words in cut(made)]
        made.close()
        made.deleteLater()
    assert not wrong, "\n".join(wrong)
