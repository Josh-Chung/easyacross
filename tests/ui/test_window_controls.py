"""The subtitle window's buttons: Start, Stop, and the PC and Mic switches, on the live window (DI1, issues #1 and #3)."""

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionButton

from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO
from realtime_subtitles.ui import theme, tokens
from tests.ui.test_subtitle_window import close_to, mouse, panel_pixel, picture, window  # noqa: F401 (a fixture)


def test_unlocked_shows_start_and_stop_and_locked_hides_them(window, qapp):
    assert window.controls.start_button.isVisible() and window.controls.stop_button.isVisible()
    window.set_locked(True)
    assert not window.controls.start_button.isVisible() and not window.controls.stop_button.isVisible()


def test_outline_only_shows_start_and_stop_only_while_the_mouse_is_over_the_window(window):
    mouse(window, over=False)
    window.set_look(theme.load_look("outline_only"))
    assert not window.controls.start_button.isVisible() and not window.controls.stop_button.isVisible()  # nothing over the video
    mouse(window, over=True)
    assert window.controls.start_button.isVisible() and window.controls.stop_button.isVisible()
    mouse(window, over=False)
    assert not window.controls.start_button.isVisible() and not window.controls.stop_button.isVisible()
    window.set_locked(True)
    mouse(window, over=True)
    assert not window.controls.start_button.isVisible()  # locked hides them on every theme


def test_outline_only_keeps_start_and_stop_while_stopped_so_the_user_sees_it_is_ready(window):
    mouse(window, over=False)
    window.set_look(theme.load_look("outline_only"))
    window.set_running(False)
    assert window.controls.start_button.isVisible() and window.controls.stop_button.isVisible()
    window.set_running(True)  # a session is on: off the video
    assert not window.controls.start_button.isVisible()
    window.set_running(False)
    assert window.controls.start_button.isVisible() and window.controls.stop_button.isVisible()


@pytest.mark.parametrize("name", [name for name in theme.THEMES if name != "outline_only"])
def test_every_other_theme_keeps_start_and_stop_with_the_mouse_away(window, name):
    mouse(window, over=False)
    window.set_look(theme.load_look("outline_only"))
    window.set_look(theme.load_look(name))
    assert window.controls.start_button.isVisible() and window.controls.stop_button.isVisible()
    mouse(window, over=True)
    mouse(window, over=False)
    assert window.controls.start_button.isVisible() and window.controls.stop_button.isVisible()


def test_start_and_stop_ask_the_app_and_only_the_one_that_applies_is_enabled(window):
    asked = []
    window.start_requested.connect(lambda: asked.append("start"))
    window.stop_requested.connect(lambda: asked.append("stop"))
    window.set_running(False)
    assert window.controls.start_button.isEnabled() and not window.controls.stop_button.isEnabled()
    window.controls.start_button.click()
    window.set_running(True)
    assert not window.controls.start_button.isEnabled() and window.controls.stop_button.isEnabled()
    window.controls.stop_button.click()
    assert asked == ["start", "stop"]


@pytest.mark.parametrize("name", theme.THEMES)
def test_a_disabled_button_is_painted_in_its_theme_s_colors_as_see_through_as_its_panel(window, qapp, name):
    window.set_look(theme.load_look(name))
    window.set_running(False)  # Stop is the disabled one
    shot = picture(window, qapp)
    ratio = shot.devicePixelRatio()
    stop = window.controls.stop_button
    edge = stop.mapTo(window, QPoint(2, stop.height() // 2))  # inside the button, clear of its word
    box = QRect(stop.mapTo(window, QPoint(0, 0)), stop.size())
    opacity = max(window.look.background_opacity, tokens.OPACITY_BACKGROUND_RANGE[0])
    for backdrop in ("#000000", "#FFFFFF"):
        image = QImage(shot.size(), QImage.Format.Format_RGB32)
        image.setDevicePixelRatio(ratio)  # the window's own scale, so the picture lands pixel for pixel
        image.fill(QColor(backdrop))
        painter = QPainter(image)
        painter.drawImage(0, 0, shot)
        painter.end()
        panel = panel_pixel(image)
        fill = QColor(window.look.disabled_surface)
        expected = QColor(*(round(opacity * a + (1 - opacity) * b) for a, b in zip(fill.getRgb()[:3], panel.getRgb()[:3])))
        assert close_to(image.pixelColor(round(edge.x() * ratio), round(edge.y() * ratio)), expected.name()), (name, backdrop)
        word = QColor(window.look.disabled_text)
        pixels = [image.pixelColor(x, y) for x in range(round(box.left() * ratio), round(box.right() * ratio))
                  for y in range(round(box.top() * ratio), round(box.bottom() * ratio))]
        assert any(close_to(pixel, word.name(), slack=6) for pixel in pixels), (name, backdrop)  # the word is drawn in it


@pytest.mark.parametrize("name", theme.THEMES)
def test_an_enabled_button_deepens_one_step_under_the_mouse_and_the_pointer_stays_an_arrow(window, qapp, name):
    """Issue #3: Start and Stop show they can be clicked by a hover color; the arrow stays, as Windows advises.

    Each button is painted through its style, at rest and as if the mouse were over it. Qt 6.12 lets only a real
    mouse put a button with a style-sheet hover rule under the mouse -- a test can neither set
    it nor send it without moving the user's pointer -- so the live window is checked by hand.
    """
    window.set_look(theme.load_look(name))
    window.set_running(False)  # Start is the enabled one
    qapp.processEvents()
    start, stop, colors = window.controls.start_button, window.controls.stop_button, theme.settings_colors()

    def fill(button, hovered: bool) -> QColor:
        option = QStyleOptionButton()
        button.initStyleOption(option)
        if hovered:
            option.state |= QStyle.StateFlag.State_MouseOver
        image = QImage(button.size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        button.style().drawControl(QStyle.ControlElement.CE_PushButton, option, painter, button)
        painter.end()
        return image.pixelColor(2, button.height() // 2)  # inside the button, clear of its word

    assert close_to(fill(start, hovered=False), colors["accent_control"]), name
    assert close_to(fill(start, hovered=True), colors["accent_control_hover"]), name
    assert start.cursor().shape() == Qt.CursorShape.ArrowCursor
    assert close_to(fill(stop, hovered=True), fill(stop, hovered=False).name()), name  # a button that cannot be clicked does not answer


def test_the_pc_and_mic_buttons_follow_start_and_stop_as_a_group_of_their_own(window, qapp):
    """Issue #1, H2: Start/Stop, then PC/Mic; the gap between the two pairs is wider than inside each."""
    pc, mic = window.controls.source_buttons[PC_AUDIO], window.controls.source_buttons[MICROPHONE]
    row = window.controls.start_button.parentWidget().layout()
    shown = [row.itemAt(index).widget() for index in range(row.count()) if row.itemAt(index).widget()]
    assert shown[:4] == [window.controls.start_button, window.controls.stop_button, pc, mic] and (pc.text(), mic.text()) == ("PC", "Mic")

    def gap(left, right):
        return right.geometry().left() - left.geometry().right()

    assert gap(window.controls.start_button, window.controls.stop_button) == gap(pc, mic) < gap(window.controls.stop_button, pc)
    assert pc.cursor().shape() == mic.cursor().shape() == Qt.CursorShape.ArrowCursor


def test_a_click_on_pc_or_mic_switches_that_source_and_the_state_shown_is_the_app_s(window, qapp):
    """Issue #1: a click asks for the switch; the controller's answer sets what shows, and sends nothing back."""
    pc, mic = window.controls.source_buttons[PC_AUDIO], window.controls.source_buttons[MICROPHONE]
    switched = []
    window.source_toggled.connect(lambda source, on: switched.append((source, on)))
    window.set_sources({PC_AUDIO: True, MICROPHONE: True})
    assert pc.isChecked() and mic.isChecked() and switched == []
    mic.click()
    assert switched == [(MICROPHONE, False)]
    window.set_sources({PC_AUDIO: False, MICROPHONE: False})
    assert not pc.isChecked() and not mic.isChecked() and switched == [(MICROPHONE, False)]
    window.set_running(False)  # stopped, a switch still works: it sets the next session's sources
    pc.click()
    assert switched[-1] == (PC_AUDIO, True)


def test_the_pc_and_mic_buttons_show_and_hide_with_start_and_stop(window, qapp):
    """Locked, the window lets clicks through, so no button shows; the hotkey works then (issue #1)."""
    buttons = list(window.controls.source_buttons.values())
    assert all(button.isVisibleTo(window) for button in buttons)
    window.set_locked(True)
    assert not any(button.isVisibleTo(window) for button in buttons)
    window.set_locked(False)
    assert all(button.isVisibleTo(window) for button in buttons)


def painted(button, panel: str, hovered: bool = False) -> QImage:
    """The button drawn through its style over the panel's color, at rest or as if the mouse were over it (see #3)."""
    option = QStyleOptionButton()
    button.initStyleOption(option)
    if hovered:
        option.state |= QStyle.StateFlag.State_MouseOver
    image = QImage(button.size(), QImage.Format.Format_ARGB32)
    image.fill(QColor(panel))
    painter = QPainter(image)
    button.style().drawControl(QStyle.ControlElement.CE_PushButton, option, painter, button)
    painter.end()
    return image


def rgb(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    raw = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(image.height(), image.bytesPerLine())
    return raw[:, : image.width() * 4].reshape(image.height(), image.width(), 4)[..., :3].astype(int)


def grey(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format.Format_Grayscale8)
    raw = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(image.height(), image.bytesPerLine())
    return raw[:, : image.width()].astype(int)


@pytest.mark.parametrize("name", theme.THEMES)
def test_a_source_switched_off_looks_off_without_color_and_still_answers_the_mouse(window, qapp, name):
    """Issue #1, H5: off is outlined, on is filled, and a greyscale copy keeps them apart.

    The switch never changes the button's size; the off label is not struck through (Josh, at the live check); and an
    off button under the mouse brightens its outline (issue #3).
    """
    look = theme.load_look(name)
    window.set_look(look)
    mic = window.controls.source_buttons[MICROPHONE]
    window.set_sources({PC_AUDIO: True, MICROPHONE: True})
    qapp.processEvents()
    on, on_size = painted(mic, look.surface), mic.sizeHint()
    window.set_sources({PC_AUDIO: True, MICROPHONE: False})
    qapp.processEvents()
    off = painted(mic, look.surface)
    assert mic.sizeHint() == on_size, name
    changed = np.abs(grey(on) - grey(off)) > 255 // 10  # a tenth of the grey range or more
    assert changed.mean() > 0.25, (name, changed.mean())
    edge = (0, mic.height() // 2)  # the outline's left side
    assert close_to(off.pixelColor(*edge), look.mark), name
    assert close_to(painted(mic, look.surface, hovered=True).pixelColor(*edge), look.original), name
    pixels = rgb(off)[2:-2, 2:-2]  # inside the outline
    fill, ink = pixels[0, 0], np.array(QColor(look.mark).getRgb()[:3])
    label = np.abs(pixels - fill).sum(axis=2) > np.abs(ink - fill).sum() / 2  # mostly the label's color
    runs = [max(map(len, "".join("1" if on else " " for on in row).split()), default=0) for row in label]
    assert max(runs) < 0.6 * QFontMetricsF(mic.font()).horizontalAdvance(mic.text()), name  # no line across it


# --- the languages (issue #2, PRD F7 and F16) ---------------------------------------------------

def texts(menu):
    return [action.text() for action in menu.actions() if action.isVisible() and not action.isSeparator()]


def in_use(menu):
    return [action.data() for action in menu.actions() if not action.icon().isNull()]


@pytest.fixture
def speaking(window):
    window.set_languages({PC_AUDIO: "ja", MICROPHONE: EN_ZH}, "fr")
    return window.controls


def test_the_language_button_names_the_language_lines_go_into_and_its_menu_every_choice(speaking):
    assert speaking.language_button.text().startswith("→ French")
    assert texts(speaking.menu) == ["PC audio: Japanese", "Microphone: English and Chinese", "Translate into: French"]
    pc, into = speaking.menu.lists[PC_AUDIO], speaking.menu.lists["translate_into"]
    assert texts(pc)[:3] == ["English and Chinese", "Detect automatically", "Choosing the language is more accurate."]
    assert len(texts(pc)) == 3 + 15 and "Portuguese" in texts(pc)  # no country: the model hears them all
    assert not pc.actions()[2].isEnabled() and "less accurate" not in " ".join(texts(pc))
    assert len(texts(into)) == 17 + 1 and texts(into)[-1] == "All languages..."
    assert in_use(pc) == ["ja"] and in_use(speaking.menu.lists[MICROPHONE]) == [EN_ZH] and in_use(into) == ["fr"]


def test_a_language_outside_the_short_list_is_listed_while_it_is_in_use(window):
    window.set_languages({PC_AUDIO: DETECT, MICROPHONE: EN_ZH}, "sv")
    assert "Swedish" in texts(window.controls.menu.lists["translate_into"])
    window.set_languages({PC_AUDIO: DETECT, MICROPHONE: EN_ZH}, "fr")
    assert "Swedish" not in texts(window.controls.menu.lists["translate_into"])


def test_a_choice_asks_the_app_and_the_menu_waits_for_its_answer(window, speaking):
    asked = []
    window.language_chosen.connect(lambda key, value: asked.append((key, value)))
    window.all_languages_asked.connect(lambda: asked.append("all"))
    for key, text in ((PC_AUDIO, "Korean"), (MICROPHONE, "Detect automatically"), ("translate_into", "German"),
                      ("translate_into", "All languages...")):
        next(action for action in speaking.menu.lists[key].actions() if action.text() == text).trigger()
    assert asked == [(PC_AUDIO, "ko"), (MICROPHONE, DETECT), ("translate_into", "de"), "all"]
    assert in_use(speaking.menu.lists[PC_AUDIO]) == ["ja"]


def test_lighter_shows_only_when_offered_and_a_click_asks_for_the_other_way(window, speaking):
    asked = []
    window.lighter_toggled.connect(asked.append)
    assert not speaking.lighter_button.isVisibleTo(window)
    window.set_lighter(True, False)
    assert speaking.lighter_button.isVisibleTo(window) and not speaking.lighter_button.isChecked()
    speaking.lighter_button.click()
    window.set_lighter(True, True)
    speaking.lighter_button.click()
    assert asked == [True, False]
    window.set_locked(True)
    assert not speaking.lighter_button.isVisible() and not speaking.language_button.isVisible()


def test_the_buttons_grow_with_their_words_and_the_marks_stay_clear_of_them(window, qapp):
    window.set_languages({PC_AUDIO: "ja", MICROPHONE: EN_ZH}, "fr")
    window.set_lighter(True, False)
    qapp.processEvents()
    controls = window.controls
    assert controls.width() >= controls.sizeHint().width()
    top, _ = window._mark_rows(window.model.marks(), controls.width())
    assert top >= controls.height()  # as wide as the buttons only: the marks go below them (issue #8)


def test_hide_is_there_at_every_width_in_every_language_clear_of_the_other_buttons(qapp):
    """docs/review-reminder.md F7: the row gives way, never Hide."""
    from realtime_subtitles.infra import wording
    from realtime_subtitles.ui.subtitle_model import SubtitleModel
    from realtime_subtitles.ui.subtitle_window import SubtitleWindow

    for language in wording.LANGUAGES:
        wording.use(language)
        made = SubtitleWindow(SubtitleModel(), theme.load_look("dark_glass"))
        made.set_languages({PC_AUDIO: EN_ZH, MICROPHONE: EN_ZH}, "zh-Hans")
        made.show()
        for width in (1600, 960, 640, 560, 480, 420, 300):
            made.resize(width, 300)
            qapp.processEvents()
            hide = made.hide_button
            assert hide.isVisible() and made.rect().contains(hide.geometry()), (language, width)
            middle = hide.geometry().center()
            assert made.childAt(middle) is hide, (language, width)  # a click there reaches it
            if width >= 480:
                assert made.controls.geometry().right() < hide.geometry().left(), (language, width)
        made.close()


def test_hide_goes_only_with_the_lock_and_in_outline_only_during_a_session_without_the_mouse(window):
    asked = []
    window.hide_requested.connect(lambda: asked.append(True))
    window.hide_button.click()
    assert asked == [True]
    for name in theme.THEMES:
        window.set_look(theme.load_look(name))
        for running in (True, False):
            window.set_running(running)
            for over in (True, False):
                mouse(window, over=over)
                gone = name == "outline_only" and running and not over
                assert window.hide_button.isVisible() is not gone, (name, running, over)
    window.set_locked(True)
    mouse(window, over=True)
    assert not window.hide_button.isVisible()


def test_the_status_marks_end_before_hide(window, qapp):
    from PySide6.QtCore import QRectF

    marks = window.model.marks()
    assert marks
    for width in (1500, 700):
        window.resize(width, 520)
        qapp.processEvents()
        padding = window._space["space_panel_padding"]
        area = QRectF(window.rect()).adjusted(padding, padding, -padding, -padding)
        top, _ = window._mark_rows(marks, area.width())
        ends = []
        window._paint_words = lambda painter, place, font, words, color: ends.append(
            place.x() + QFontMetricsF(font).horizontalAdvance(words))
        window._paint_icon = lambda *drawn: None
        window._paint_marks(None, marks, area)
        assert max(ends) <= (window.hide_button.geometry().left() if top == 0 else area.right() + 1), width
        del window._paint_words, window._paint_icon
