"""Every subtitle line of both sources starts on one left edge, and a growing partial stays where it is (H3, the M5 gate)."""

import numpy as np
import pytest
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from realtime_subtitles.pipeline.coordinator import TRANSLATED
from realtime_subtitles.recognition.engine import MICROPHONE, PARTIAL, PC_AUDIO, SHORT_LABELS, RecognitionEvent
from realtime_subtitles.ui import theme, tokens
from tests.ui.test_subtitle_window import FIRST, glide_window, line, picture, show  # noqa: F401 (a fixture)

LONG = ("我觉得可以，不过在改任何一行代码之前，我们先写一个很小的测试，看着它失败，然后再动手，这样每一步都有依据，"
        "以后谁来接手都能看明白当时为什么要这样做")
SPOKEN = {PC_AUDIO: ["and the", "and the first step is to write"], MICROPHONE: ["我觉得", "我觉得可以先这样"]}


@pytest.mark.parametrize("marks", [True, False], ids=["marks shown", "marks hidden"])
def test_original_translation_and_partial_lines_of_both_sources_share_one_left_edge(glide_window, qapp, marks):  # noqa: F811
    painted, paint = [], glide_window._paint_words

    def spy(painter, origin, font, words, color):
        if words not in SHORT_LABELS.values():  # a mark's own label sits inside its box
            painted.append((words, round(origin.x(), 1)))
        paint(painter, origin, font, words, color)

    glide_window._paint_words = spy
    glide_window.set_show_source_marks(marks)
    show(glide_window, FIRST, line(2, LONG, MICROPHONE, translation="I think it works.", status=TRANSLATED))
    edges = set()
    for step in range(2):  # both partials, then both grown
        show(glide_window, *[RecognitionEvent(PARTIAL, texts[step], source, 9.0, 10.0 + step, "")
                             for source, texts in SPOKEN.items()])
        painted.clear()
        picture(glide_window, qapp)
        words = [text for text, _ in painted]
        assert {FIRST.final.text, FIRST.translation, "I think it works.", *(texts[step] for texts in SPOKEN.values())} \
            <= set(words), words
        assert len(words) >= 7, words  # the long line took two rows or more
        edges |= {x for _, x in painted}
    assert len(edges) == 1, edges  # every row, before and after the partials grew


def translation_ink(window, qapp, translation: str) -> np.ndarray:
    """Where the translation's own pixels are: the window with it, against the same window with it blank."""
    shots = []
    for text in (translation, ""):
        window.model.reset()
        show(window, line(1, "one", translation=text, status=TRANSLATED))
        QTest.qWait(tokens.MOTION_SCROLL_MS + 100)
        shot = picture(window, qapp).convertToFormat(QImage.Format.Format_RGB32)
        shots.append(np.frombuffer(shot.constBits(), np.uint8).reshape(shot.height(), -1, 4)[:, :, :3].astype(int))
    if shots[0].shape != shots[1].shape:
        raise AssertionError("the window changed its size")
    return np.abs(shots[0] - shots[1]).max(axis=2) > 60


@pytest.mark.parametrize("name", ["dark_glass", "outline_only"])
def test_a_right_to_left_line_runs_from_the_right_edge(glide_window, qapp, name):  # noqa: F811
    """Issue #2, PRD F11, in both ways the window draws text. The line ends in a flat stroke, which belongs on its
    left; drawn left to right it stood on the right."""
    glide_window.set_look(theme.load_look(name))
    ink = translation_ink(glide_window, qapp, "مرحبا بالعالم ________")
    columns = np.flatnonzero(ink.any(axis=0))
    left, right, width = columns.min(), columns.max(), ink.shape[1]
    assert right > width * 0.95 and left > width / 2
    part = (right - left) // 5

    def tall(piece):
        rows = np.flatnonzero(piece.any(axis=1))
        return rows.max() - rows.min()

    assert tall(ink[:, left:left + part]) < tall(ink[:, right - part:right]) / 2


def test_a_left_to_right_line_still_starts_on_the_left(glide_window, qapp):  # noqa: F811
    ink = translation_ink(glide_window, qapp, "Peace")
    assert np.flatnonzero(ink.any(axis=0)).max() < ink.shape[1] / 2


def test_a_long_right_to_left_line_wraps_with_every_row_at_the_right_edge(glide_window, qapp):  # noqa: F811
    ink = translation_ink(glide_window, qapp, "هذا سطر طويل جدا يجب أن يلتف على أكثر من صف واحد " * 4)
    rows = np.flatnonzero(ink.any(axis=1))
    halves = np.array_split(np.arange(rows.min(), rows.max() + 1), 2)
    ends = [np.flatnonzero(ink[half].any(axis=0)).max() for half in halves]
    assert max(ends) - min(ends) < ink.shape[1] * 0.02 and min(ends) > ink.shape[1] * 0.95
