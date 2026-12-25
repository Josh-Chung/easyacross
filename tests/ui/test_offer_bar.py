"""The language question's row on the subtitle window (issue #2, PRD F15)."""

import pytest

from realtime_subtitles.infra import wording
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme
from tests.ui.test_subtitle_window import FIRST, glide_window, line, show  # noqa: F401 (a fixture)


def question():
    return t("{sounds} Switch for better accuracy?",
             sounds=t("The microphone sounds like {language}.", language="Portuguese (Brazil)"))


@pytest.fixture(params=[wording.ENGLISH, wording.SIMPLIFIED, wording.TRADITIONAL])
def interface(request):
    wording.use(request.param)
    yield request.param
    wording.use(wording.ENGLISH)


@pytest.mark.parametrize("width", [900, 380])
def test_the_question_fits_under_the_buttons_and_the_lines_start_below_it(glide_window, qapp, interface, width):  # noqa: F811
    glide_window.set_locked(False)
    glide_window.resize(width, 300)
    show(glide_window, FIRST, line(2, "two"), line(3, "three"), line(4, "four"))
    glide_window.ask_offer(question())
    qapp.processEvents()
    bar = glide_window.offer
    assert bar.isVisible() and glide_window.rect().contains(bar.geometry())
    assert bar.y() >= glide_window.controls.geometry().bottom()
    words = bar.words
    assert words.width() >= (words.sizeHint().width() if not words.wordWrap() else 0)
    assert words.height() >= words.heightForWidth(words.width())  # every row of it shows
    for button in (bar.switch_button, bar.no_button):
        assert bar.rect().contains(button.geometry()) and button.width() >= button.sizeHint().width()
    glide_window.controls.hide()
    bar.setStyleSheet("")
    drawn_from = []
    paint = glide_window._paint_block
    glide_window._paint_block = lambda painter, *rest, **more: (
        drawn_from.append(painter.clipBoundingRect().top()) if painter else None, paint(painter, *rest, **more))[1]
    glide_window.grab()
    assert drawn_from and min(drawn_from) >= bar.geometry().bottom()


@pytest.mark.parametrize("name", ["dark_glass", "outline_only"])
def test_a_new_look_reaches_a_question_already_shown(glide_window, qapp, name):  # noqa: F811
    glide_window.set_locked(False)
    glide_window.ask_offer(question())
    glide_window.set_look(theme.load_look(name))
    assert theme.load_look(name).surface in glide_window.offer.styleSheet() and glide_window.offer.isVisible()
