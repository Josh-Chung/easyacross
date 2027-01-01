"""Test my PC's window (audio-and-recognition.md RE6; subtitle-output.md DI4): opened from the tray.

It says what the test does and starts nothing until the user clicks Start.
The test runs as its own hidden program (--test-my-pc), so the window's own
work never counts in the measurement, and Cancel -- or closing the window --
ends it at once. The window follows the program's progress lines and, at the
end, shows the advice first and the numbers below it. What the advice asks
for is one click away and goes through the settings like any change
(Settings Contract row 18): other threads, or, when only one source keeps
up, a button for each source, so the user picks which to turn off. Advice
that this PC is too slow offers nothing to click. It will not start while a
session runs, since a session would compete with the test for the
processor, and it warns if a session starts during the test.

The user picks what is tested: English and Chinese, or the languages chosen
for the two sources (issue #2, PRD F12). There the advice may also be one
lighter model for both.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton

from realtime_subtitles.app.two_models import LIGHTER
from realtime_subtitles.infra import wording
from realtime_subtitles.infra.wording import t
from realtime_subtitles.pctest import test_my_pc as check
from realtime_subtitles.recognition.engine import EN_ZH, MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.choices import spoken_now
from realtime_subtitles.ui.button_keys import esc_presses
from realtime_subtitles.ui.language_menu import spoken_name
from realtime_subtitles.ui.settings_parts import Choice, HelpText, Page, WarningText, measure, style_sheet
from realtime_subtitles.ui.tray import APP_NAME, app_icon

CLI_PROGRAM = "EasyAcross-cli.exe"  # the build's console program (packaging/realtime_subtitles.spec)
STEPS = 1000  # the bar counts in thousandths of a run


def check_command(report: Path, mine: bool = False) -> list[str]:
    """The hidden program: the build's console program, or the app's module when run from source."""
    if getattr(sys, "frozen", False):
        program = [str(Path(sys.executable).with_name(CLI_PROGRAM))]
    else:
        program = [sys.executable, "-m", "realtime_subtitles.app.main"]
    return [*program, "--test-my-pc", "--report", str(report), "--language", wording.language(),
            *(["--my-languages"] if mine else [])]


def spawn_check(report: Path, mine: bool = False):
    """Start the hidden program, its output read line by line as UTF-8, with no console window."""
    return subprocess.Popen(check_command(report, mine), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                            creationflags=subprocess.CREATE_NO_WINDOW)


def start_thread(work) -> None:
    threading.Thread(target=work, name="test-my-pc", daemon=True).start()


def _english_and_chinese_intro() -> str:
    return t(
        "Test my PC checks whether this PC keeps up with live subtitles. It plays a public test slice -- six "
        "minutes of people talking in English and Chinese -- through the speech model on both sources at once, as "
        "a session would, for 10 minutes. If that is too slow, it tries 1 thread, then one source, up to 30 "
        "minutes in all. Use the PC as you usually do, plugged in. No microphone or speaker is opened. The first "
        "time, it downloads the 12 MB test slice.")


def _my_languages_intro() -> str:
    return t(
        "Test my PC checks whether this PC keeps up with the languages you chose for PC audio and the microphone. It "
        "plays a public test slice through their speech models at once, as a session would, for 10 minutes. If that "
        "is too slow, it tries 1 thread, then one source, up to 30 minutes in all; a PC short of memory gets one more "
        "run, with one lighter model. It measures speed and memory, not mistakes: the slice is in English and Chinese. Use the PC as you "
        "usually do, plugged in. No microphone or speaker is opened. The first time, it downloads the 12 MB test "
        "slice.")


class TestMyPcWindow(Page):
    _line = Signal(str)  # from the watching thread
    _ended = Signal(int, object)  # from the watching thread: the exit code, and the report or None

    def __init__(self, settings: dict, spawn=spawn_check, runner=start_thread):
        super().__init__()
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowTitle(t("Test my PC - {app}", app=APP_NAME))
        self.setWindowIcon(app_icon())
        self.setStyleSheet(style_sheet())
        self._spawn, self._runner = spawn, runner
        self._settings = settings
        self._threads = settings["recognition"]["threads"]
        self._two_at_once = settings["speech_models"]["two_at_once"]
        self._session, self._process, self._scratch = False, None, None
        self._cancelled, self._run, self._printed = False, "", []
        self._advice = None  # the last test's recommendation, until it is applied
        self.group(t("Test my PC"))
        self.what = Choice()
        self.what.setSizeAdjustPolicy(Choice.SizeAdjustPolicy.AdjustToContents)
        self.what.addItem(t("English and Chinese"), False)
        self.what.addItem("", True)
        self.what.setCurrentIndex(int(any(spoken != EN_ZH for spoken in self._spoken())))
        self.what.currentIndexChanged.connect(self._say_intro)
        self.row(t("Languages to test"), self.what)
        self.intro = HelpText()
        self._name_languages()
        self._say_intro()
        self.full_row(self.intro)
        self.bar = QProgressBar()
        self.bar.setRange(0, STEPS)
        self.bar.setTextVisible(False)  # the words below say it
        self.full_row(self.bar)
        self.status, self.warning = HelpText(live=True), WarningText()
        self.full_row(self.status)
        self.full_row(self.warning)
        self.advice = QLabel()
        self.advice.setWordWrap(True)
        self.advice.setFixedWidth(measure())  # wrapped at the same measure as the text around it
        self.full_row(self.advice)
        self.apply = QPushButton()
        self.turn_off = {PC_AUDIO: QPushButton(t("Turn off PC audio")),
                         MICROPHONE: QPushButton(t("Turn off the microphone"))}
        self.offers = self._side_by_side([self.apply, *self.turn_off.values()])  # right under the advice they apply
        self.full_row(self.offers)
        self.details = HelpText()
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)  # to copy the numbers
        # the numbers are a group of their own, set apart from the advice above as a group is (H2)
        self.details.setContentsMargins(0, self._space["space_settings_section"] - self._space["space_settings_row"], 0, 0)
        self.full_row(self.details)
        self.action, self.cancel, self.close_button = QPushButton(t("Start")), QPushButton(t("Cancel")), QPushButton(t("Close"))
        # no labels on this page: the buttons start at the text's own edge (H3)
        self.full_row(self._side_by_side([self.action, self.cancel, self.close_button]))
        self.action.clicked.connect(self._start)
        self.cancel.clicked.connect(self._cancel)
        self.apply.clicked.connect(lambda: self._apply())  # never Qt's "checked" taken for a source
        for source, button in self.turn_off.items():
            button.clicked.connect(lambda checked=False, source=source: self._apply(source))
        self.close_button.clicked.connect(self.close)
        esc_presses(self, self.close_button, unless=lambda: self._process is not None)
        self._line.connect(self._show_line)
        self._ended.connect(self._show_end)
        self._idle()

    def _spoken(self) -> list[str]:
        return [spoken_now(self._settings, source) for source in check.BOTH]

    def _name_languages(self) -> None:
        names = t(", ", context="list").join(dict.fromkeys(map(spoken_name, self._spoken())))
        self.what.setItemText(1, t("My languages: {languages}", languages=names))

    def _say_intro(self) -> None:
        self.intro.say(_my_languages_intro() if self.what.currentData() else _english_and_chinese_intro())

    # --- what the app tells it ---

    def open(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def reflect(self, section: str, key: str, value) -> None:
        if (section, key) == ("recognition", "threads"):
            self._threads = value
            self._offer()
        elif (section, key) == ("speech_models", "two_at_once"):
            self._two_at_once = value
            self._offer()
        elif section == "languages":
            self._name_languages()

    def set_running(self, running: bool) -> None:
        """A session started or stopped."""
        self._session = running
        if self._process is not None:
            self.warning.say([t("A session started during the test, so its numbers mix the two. Cancel, stop the "
                                "session, then start the test again.")] if running else [])
        else:
            self.warning.say([self._session_runs()] if running else [])
            self.action.setEnabled(not running)

    def closeEvent(self, event) -> None:
        self._cancel()  # closing ends a running test, as Cancel does
        super().closeEvent(event)

    # --- the test ---

    def _idle(self) -> None:
        self._advice = None
        self._offer()
        self.intro.setHidden(False)
        for widget in (self.bar, self.cancel, self.advice, self.details, self.status):
            widget.setHidden(True)
        self.warning.say([self._session_runs()] if self._session else [])
        self.action.setEnabled(not self._session)

    @staticmethod
    def _session_runs() -> str:
        return t("Stop the session first: it would compete with the test for the processor.")

    def _start(self) -> None:
        if self._session or self._process is not None:
            return
        self._idle()
        self._cancelled, self._run, self._printed = False, "", []
        self._scratch = Path(tempfile.mkdtemp(prefix="test-my-pc-"))
        report = self._scratch / "report.json"
        try:
            self._process = self._spawn(report, self.what.currentData())
        except OSError as error:
            self._finish()
            self.warning.say([t("Test my PC could not start: {error}", error=error)])
            self.action.setText(t("Try again"))
            return
        self.action.setHidden(True)
        self.what.setEnabled(False)
        self.cancel.setHidden(False)
        self.cancel.setEnabled(True)
        self.bar.setHidden(False)
        self.bar.setValue(0)
        self.status.say(t("Starting ..."))
        self._runner(partial(self._watch, self._process, report))

    def _watch(self, process, report: Path) -> None:
        """The watching thread: never touches a widget, only emits."""
        try:
            for line in process.stdout:
                self._line.emit(line.rstrip("\r\n"))
            code = process.wait()
            result = json.loads(report.read_text(encoding="utf-8")) if code == 0 and report.is_file() else None
        except Exception as error:  # never a window left waiting for an end that never comes
            self._line.emit(t("Test my PC stopped: {error}", error=error))
            code, result = 1, None
        self._ended.emit(code, result)

    def _cancel(self) -> None:
        if self._process is not None and not self._cancelled:
            self._cancelled = True
            self.cancel.setEnabled(False)
            self._process.terminate()

    def _show_line(self, line: str) -> None:
        event = check.progress_of(line)
        if event is None:
            if line.strip():
                self._printed = (self._printed + [line.strip()])[-3:]  # what it said last, should it fail
            return
        if "run" in event:  # "Run 1 of up to 3: 2 threads, both sources", in this window's words
            self._run = check.run_label(event["run"], check.Setup(event["threads"], tuple(event["sources"]), event["lighter"]),
                                        event["most"])
            self.bar.setValue(0)
            self.status.say(self._run)
            return
        elapsed, total = event["elapsed"], event["total"]
        self.bar.setValue(round(elapsed / total * STEPS) if total else STEPS)
        self.status.say(f"{self._run} -- {check.tick_text(elapsed, total)}")

    def _show_end(self, code: int, result) -> None:
        cancelled = self._cancelled
        self._finish()
        self.action.setHidden(False)
        if cancelled:
            self.status.say(t("Test stopped. Nothing was changed."))
            self.action.setText(t("Start again"))
        elif result is None:
            self.warning.say(self._printed or [t("Test my PC stopped with exit code {code}.", code=code)])
            self.action.setText(t("Try again"))
        else:
            self._show_result(result)

    def _finish(self) -> None:
        self._process = None
        self.what.setEnabled(True)
        if self._scratch is not None:
            shutil.rmtree(self._scratch, ignore_errors=True)
            self._scratch = None
        self.cancel.setHidden(True)
        self.bar.setHidden(True)
        self.status.setHidden(True)
        self.action.setEnabled(not self._session)

    def _show_result(self, result: dict) -> None:
        self.intro.setHidden(True)  # the advice comes first now (H1); Start again shows it once more
        self.advice.setText(result["advice"])
        self.advice.setHidden(False)
        self.details.say_lines([line for line in result["details"] if line.strip()])
        self._advice = result["recommendation"]
        self._offer()
        self.action.setText(t("Start again"))

    def _offer(self) -> None:
        """The buttons for what the advice asks and is not so already; none for a PC too slow."""
        advice = self._advice if self._advice and self._advice["passed"] else None
        one_source = advice is not None and advice["one_source"]
        if advice is not None:
            using, other_threads = check.threads_text(advice["threads"]), advice["threads"] != self._threads
            lighter = advice["lighter"] and self._two_at_once != LIGHTER
            self.apply.setText(t("Use {threads}", threads=using) if not lighter else
                               t("Use the lighter model and {threads}", threads=using) if other_threads else
                               t("Use the lighter model"))
        self.apply.setHidden(advice is None or one_source or not (other_threads or lighter))
        for button in self.turn_off.values():
            button.setHidden(not one_source)
        self.offers.setHidden(all(button.isHidden() for button in (self.apply, *self.turn_off.values())))

    def _apply(self, source: str = "") -> None:
        """The advice, applied through the settings: its threads, and the source the user chose to turn off."""
        threads, lighter = self._advice["threads"], self._advice["lighter"]
        self._advice = None
        self._offer()
        if threads != self._threads:
            self._threads = threads
            self.changed.emit("recognition", "threads", threads)
        if lighter and self._two_at_once != LIGHTER:
            self.changed.emit("speech_models", "two_at_once", LIGHTER)
        if source:
            self.changed.emit("sources", source, False)
        using = check.threads_text(threads)
        if source == PC_AUDIO:
            self.status.say(t("Done: PC audio is switched off (the tray switches it back on), and sessions from the "
                              "next Start use {threads}.", threads=using))
        elif source == MICROPHONE:
            self.status.say(t("Done: the microphone is switched off (the tray switches it back on), and sessions from "
                              "the next Start use {threads}.", threads=using))
        elif lighter:
            self.status.say(t("Done: one lighter model hears both languages, and sessions from the next Start use "
                              "{threads}.", threads=using))
        else:
            self.status.say(t("Done: sessions from the next Start use {threads}.", threads=using))
