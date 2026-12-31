"""Enter and Esc in the app's windows, and the button each question starts on (ui/button_keys.py)."""

import copy
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from realtime_subtitles.app.model_download import plan_download
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.ui import test_my_pc_window as pc_window
from realtime_subtitles.ui.button_keys import EnterPresses
from realtime_subtitles.ui.model_download_window import ModelDownloadWindow
from realtime_subtitles.ui.reset_question import ResetQuestion
from realtime_subtitles.ui.switch_translator import SwitchTranslatorWindow
from realtime_subtitles.ui.update_window import UpdateWindow
from tests.app.test_model_download import FakeServer, tiny_spec
from tests.ui.test_interface_language import NoKeys
from tests.ui.test_test_my_pc_window import Later
from tests.ui.test_update_window import NEW, RELEASES


@pytest.fixture
def enter(qapp):
    made = EnterPresses()
    yield made
    qapp.removeEventFilter(made)


@pytest.fixture
def button(qapp):
    made = QPushButton("one")
    made.presses = []
    made.clicked.connect(lambda: made.presses.append(1))
    made.show()
    yield made
    made.close()


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_enter_presses_the_button_the_keyboard_is_on(enter, button, key):
    QTest.keyClick(button, key)
    assert button.presses == [1]
    button.setEnabled(False)
    QTest.keyClick(button, key)
    assert button.presses == [1]


def test_a_held_enter_and_enter_with_ctrl_press_nothing(enter, button):
    held = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier, "\r", True)
    QApplication.sendEvent(button, held)
    QTest.keyClick(button, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    assert button.presses == []


def test_enter_in_a_question_answers_as_the_button_it_is_on(enter, qapp):
    for which, answer in (("restore_button", 1), ("cancel_button", 0)):
        question, answers = ResetQuestion("Restore?", [], []), []
        question.finished.connect(answers.append)
        question.show()
        getattr(question, which).setFocus()
        QTest.keyClick(getattr(question, which), Qt.Key.Key_Return)
        assert answers == [answer]


def ready(window):
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    return QApplication.focusWidget()


def switch():
    made = SwitchTranslatorWindow(copy.deepcopy(load_defaults()), keys=NoKeys())
    made.open()
    return made


def update(own="0.7.0"):
    made = UpdateWindow(own)
    made.open(NEW, RELEASES, offered=True)
    return made


def download():
    made = ModelDownloadWindow(planner=lambda spec, failing=(): plan_download(tiny_spec(), Path("nowhere"), failing,
                                                                              lambda folder: 10**9),
                               opener=FakeServer(), runner=lambda work: None)
    made.open()
    return made


def pc_test():
    made = pc_window.TestMyPcWindow(copy.deepcopy(load_defaults()), spawn=lambda *a, **k: None, runner=Later())
    made.open()
    return made


@pytest.mark.parametrize("build, starts_on", [
    (switch, "not_now"),  # never on a paid service (B2)
    (update, "update_button"),
    (lambda: update("0.8.0"), "later"),  # going back: Cancel
    (download, "action"),
])
def test_each_question_starts_on_its_main_or_its_safe_button(qapp, build, starts_on):
    window = build()
    assert ready(window) is getattr(window, starts_on)
    window.close()


@pytest.mark.parametrize("build", [switch, update, lambda: update("0.8.0"), download, pc_test])
def test_esc_leaves_a_question(qapp, build):
    window = build()
    QTest.keyClick(ready(window), Qt.Key.Key_Escape)
    assert not window.isVisible()


def test_esc_never_stops_work_that_runs(qapp):
    updating, downloading, testing = update(), download(), pc_test()
    stopped = []
    updating.cancel_asked.connect(lambda: stopped.append("update"))
    updating.update_button.click()
    downloading.action.click()
    testing._process = object()
    for window in (updating, downloading, testing):
        ready(window)
        QTest.keyClick(window, Qt.Key.Key_Escape)
        assert window.isVisible()
    assert not stopped and not downloading._stop.is_set()
    testing._process = None
    for window in (updating, downloading, testing):
        window.close()
