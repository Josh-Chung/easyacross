"""Every window for every body (.workflow-references/usability.md UX10): each control has a name a screen reader can
read, shows when the keyboard has reached it, and is at least 24 pixels to click."""

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractSpinBox, QApplication, QComboBox, QKeySequenceEdit, QLineEdit, QListWidget, QPlainTextEdit,
    QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget,
)
from shiboken6 import delete

from realtime_subtitles.app.model_download import plan_download
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.quota import Usage
from realtime_subtitles.ui import test_my_pc_window as pc_window
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.card_review import CardReview
from realtime_subtitles.ui.focus_ring import FocusRing, _Ring
from realtime_subtitles.ui.lookup_history import LookupHistoryWindow
from realtime_subtitles.ui.lookup_popup import LookupPopup
from realtime_subtitles.ui.model_download_window import ModelDownloadWindow
from realtime_subtitles.ui.settings_window import SettingsWindow
from realtime_subtitles.ui.subtitle_model import SubtitleModel
from realtime_subtitles.ui.subtitle_window import SubtitleWindow
from realtime_subtitles.ui.switch_translator import SwitchTranslatorWindow
from realtime_subtitles.ui.update_window import UpdateWindow
from tests.app.test_model_download import FakeServer, tiny_spec
from tests.ui.test_interface_language import NoKeys, QuietMeter, popup_states
from tests.ui.test_test_my_pc_window import Later
from tests.ui.test_update_window import NEW, RELEASES

CONTROLS = (QAbstractButton, QComboBox, QLineEdit, QKeySequenceEdit, QAbstractSpinBox, QSlider, QListWidget, QPlainTextEdit)
SMALLEST = 24  # WCAG 2.2 AA, pixels at 100% scaling


def controls(root: QWidget) -> list[QWidget]:
    """What can be used now; the field inside a list or a number box belongs to it."""
    inside = (QComboBox, QAbstractSpinBox, QKeySequenceEdit)
    return [one for one in root.findChildren(QWidget)
            if isinstance(one, CONTROLS) and one.isVisible() and not one.objectName().startswith("qt_")
            and not isinstance(one.parent(), inside) and not isinstance(one.parent().parent(), inside)]


def name(control: QWidget) -> str:
    interface = QAccessible.queryAccessibleInterface(control)
    return interface.text(QAccessible.Text.Name).strip() if interface else ""


def shows_focus(control: QWidget) -> bool:
    window = control.window()
    above = control.parentWidget()
    while above is not None and not isinstance(above, QScrollArea):
        above = above.parentWidget()
    if above is not None:
        above.ensureWidgetVisible(control)  # as Tab does: the last test
    room = QRect(control.mapTo(window, control.rect().topLeft()), control.size()).adjusted(-4, -4, 4, 4)
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window), "only the active window shows where the keyboard is"
    QTest.keyClick(window, Qt.Key.Key_Tab)  # from here on the keyboard is in use
    control.setFocus(Qt.FocusReason.TabFocusReason)
    QApplication.processEvents()
    assert QApplication.focusWidget() in (control, *control.findChildren(QWidget))
    with_focus = window.grab(room).toImage()
    control.clearFocus()
    QApplication.processEvents()
    return with_focus != window.grab(room).toImage()


def settings_pages(qapp):
    settings = copy.deepcopy(load_defaults())
    window = SettingsWindow(settings, list_devices=lambda: [], meter=QuietMeter(), keys=NoKeys(),
                            usage=lambda: Usage(None), version="0.7.0")
    window.updates.show_versions(RELEASES)
    window.show()
    for row, page in enumerate(window.pages):
        window.page_list.setCurrentRow(row)
        QApplication.processEvents()
        yield page.title, window


def popup(qapp):
    made = LookupPopup(copy=lambda text: None, screen_hotkey=lambda: "Ctrl+Alt+R")
    for state in popup_states():
        made.show_state(state)
        made.show()
        yield f"popup {state.kind}", made
    made.edit()  # the last came from the screen
    yield "popup editing", made


def subtitles(qapp):
    made = SubtitleWindow(SubtitleModel(pairs=4), theme.load_look(theme.DEFAULT_THEME), True)
    made.controls.set_languages({PC_AUDIO: "en", MICROPHONE: "zh-Hans"}, "zh-Hans")
    made.resize(900, made.natural_height())
    made.show()
    yield "subtitles", made
    made.show_no_translator("No Microsoft Translator key is kept.")
    yield "subtitles, no key", made
    made.no_translator.withdraw()
    made.show_microphone_off("The microphone turned off after 5 minutes without words.")
    yield "subtitles, microphone off", made


def update(qapp):
    made = UpdateWindow("0.7.0")
    made.open(NEW, RELEASES, offered=True)
    yield "update", made


def history(qapp):
    made = LookupHistoryWindow(copy=lambda text: None)
    made.open([])
    yield "lookups", made


def switch(qapp):
    made = SwitchTranslatorWindow(copy.deepcopy(load_defaults()), keys=NoKeys())
    made.show()
    yield "switch translator", made


@pytest.fixture
def ring(qapp):
    made = FocusRing()
    yield made
    qapp.removeEventFilter(made)
    qapp.focusChanged.disconnect(made._focus_moved)


def download(qapp):
    made = ModelDownloadWindow(planner=lambda spec, failing=(): plan_download(tiny_spec(), Path("nowhere"), failing,
                                                                              lambda folder: 10**9),
                               opener=FakeServer(), runner=lambda work: None)
    made.open()
    yield "download", made


def pc_test(qapp):
    made = pc_window.TestMyPcWindow(copy.deepcopy(load_defaults()), spawn=lambda *a, **k: None, runner=Later())
    made.open()
    yield "test my PC", made


def review(qapp):
    card = SimpleNamespace(text="word", translation="词", language="en", into="zh-Hans")
    made = QWidget()
    QVBoxLayout(made).addWidget(inside := CardReview(SimpleNamespace(due=lambda: [card], answer=lambda *a: True), None))
    inside.begin()
    made.show()
    yield "review", made
    inside._turn()
    yield "review, turned", made


WINDOWS = {"settings": settings_pages, "subtitles": subtitles, "update": update, "lookups": history, "switch": switch,
           "popup": popup, "download": download, "test my PC": pc_test, "review": review}


@pytest.mark.parametrize("which", WINDOWS)
def test_every_control_has_a_name_shows_the_keyboard_and_is_large_enough(qapp, ring, which):
    wrong, seen, made = [], 0, None
    for place, made in WINDOWS[which](qapp):
        QApplication.processEvents()
        for control in controls(made):
            seen += 1
            what = f"{place}: {type(control).__name__} '{name(control)}'"
            if not name(control):
                wrong.append(f"{what} has no name")
            if min(control.width(), control.height()) < SMALLEST:
                wrong.append(f"{what} is {control.width()} x {control.height()}")
            if control.isEnabled() and control.focusPolicy() & Qt.FocusPolicy.TabFocus and not shows_focus(control):
                wrong.append(f"{what} does not show the keyboard")
    made.close()
    made.deleteLater()
    assert seen
    assert not wrong, "\n".join(sorted(set(wrong)))


def test_the_ring_follows_tab_goes_at_a_click_and_outlives_its_window(qapp, ring):
    window = QWidget()
    line = QVBoxLayout(window)
    first, second = QPushButton("first"), QPushButton("second")
    line.addWidget(first)
    line.addWidget(second)
    window.show()
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    first.setFocus()
    shown = lambda: [one.geometry() for one in window.findChildren(_Ring) if one.isVisible()]
    assert shown() == []  # nobody who uses the mouse sees it
    QTest.keyClick(first, Qt.Key.Key_Tab)
    assert len(shown()) == 1 and shown()[0].contains(second.geometry())
    second.move(second.x(), second.y() + 3)
    assert shown()[0].contains(second.geometry())
    QTest.mouseClick(first, Qt.MouseButton.LeftButton)
    assert shown() == []
    QTest.keyClick(first, Qt.Key.Key_Tab)
    window.close()
    delete(window)
    other = QPushButton("other")
    other.show()
    other.activateWindow()
    assert QTest.qWaitForWindowActive(other)
    other.setFocus()  # the ring's window is gone: no error
    other.close()


def test_tab_reaches_every_control_of_a_long_page_and_brings_it_into_view(qapp, ring):
    for title, window in settings_pages(qapp):
        if title != "General":
            continue
        window.resize(window.width(), 400)
        window.activateWindow()
        assert QTest.qWaitForWindowActive(window)
        page, area = window.pages[window.page_list.currentRow()], window._stack.currentWidget()
        window.page_list.setFocus()
        reached = []
        for _ in range(60):
            QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)
            now = QApplication.focusWidget()
            if not page.isAncestorOf(now) or now in reached:
                break
            reached.append(now)
            top = now.mapTo(area.viewport(), now.rect().topLeft()).y()
            assert 0 <= top and top + now.height() <= area.viewport().height(), name(now)
        usable = [one for one in controls(page) if one.isEnabled() and one.focusPolicy() & Qt.FocusPolicy.TabFocus]
        assert len(reached) == len(usable) > 10
    window.close()
    window.deleteLater()


def test_open_settings_leads_to_the_key_field(qapp):
    for _, window in settings_pages(qapp):
        pass
    window.open_translation()
    assert window.page_list.currentItem().text() == "Translation" and window._translation.key_edit.hasFocus()
    window.close()
    window.deleteLater()
