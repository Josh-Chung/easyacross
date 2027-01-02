"""The download window (packaging-and-release.md PK3, RE5): a speech model, downloaded once -- or, with its own
words, the model that reads the text on the screen (docs/screen-lookup.md F4) or the natural English voice
(docs/natural-voice.md F4).

It opens when the app starts without a speech model it needs, when a Start
finds a file of one missing or wrong, and when the user picks a spoken
language whose model is not on this PC (issue #2). It names the model, its size, where it
comes from and where it goes, and fetches nothing until the user clicks
Download. While it downloads, a bar fills and Cancel stops it; what arrived
is kept, and the next Download continues from there. A dropped connection is
tried again by itself first (app/model_download.py). A file that fails its
SHA-256 check is deleted and named, with Retry. Before a download the user can
choose another folder for the speech models (ui/model_folder.py). Closing the window stops a
download as Cancel does, and, with the model not in place, means Not now. The
download runs on its own thread; the window
hears its progress through queued signals.
"""

import threading
import time
from functools import partial

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton

from realtime_subtitles.app import model_download
from realtime_subtitles.app.model_download import ATTEMPTS, DownloadPlan, ModelNotReady, megabytes, no_room, plan_download
from realtime_subtitles.infra import pinned
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.models import ModelSpec
from realtime_subtitles.ui.button_keys import esc_presses
from realtime_subtitles.ui.model_folder import ModelFolder
from realtime_subtitles.ui.settings_languages import heard
from realtime_subtitles.ui.settings_parts import HelpText, Page, WarningText, start_thread, style_sheet
from realtime_subtitles.ui.tray import APP_NAME, app_icon

STEPS = 1000  # the bar counts in thousandths, whatever the size


class ModelDownloadWindow(Page):
    ready = Signal()  # every file downloaded and matching its pin
    declined = Signal()  # closed with the model not in place: not now
    working = Signal(bool)  # a download, or a copy to another folder, is going on
    _progressed = Signal(int, int)  # from the download thread
    _unpacking = Signal()  # from the download thread: an archive has arrived and is being taken apart
    _finished = Signal(object)  # from the download thread: the problems left, or None when stopped

    def __init__(self, planner=plan_download, opener=pinned.open_url, runner=start_thread, pause=time.sleep,
                 folder: str = "", pick_folder=None):
        super().__init__()
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowIcon(app_icon())
        self.setStyleSheet(style_sheet())
        self._planner, self._opener, self._runner, self._pause = planner, opener, runner, pause
        self._plan: DownloadPlan | None = None
        self._spec: ModelSpec | None = None  # the model asked for
        self._failing: set[str] = set()  # files a full check found wrong, though their size is right
        self._running = False  # a session runs: no Start is needed
        self._working, self._complete, self._stop = False, False, threading.Event()
        self.group(t("Download"))
        self.why = HelpText()
        self.full_row(self.why)
        self.purpose = HelpText()
        self.full_row(self.purpose)
        self.model, self.size, self.source, self.folder = QLabel(), QLabel(), QLabel(), QLabel()
        for label in (self.source, self.folder):
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)  # to copy the folder
        self.row(t("Model"), self.model)
        self.row(t("Size"), self.size)
        self.row(t("From"), self.source)
        self.row(t("Saved in"), self.folder)
        self.folder_choice = ModelFolder(self, folder, pick_folder, runner)
        self.folder_choice.chosen.connect(lambda chosen: self.changed.emit("speech_models", "folder", chosen))
        self.folder_choice.busy.connect(lambda on: self.action.setEnabled(not on))
        self.folder_choice.busy.connect(self.working)
        self.bar = QProgressBar()
        self.bar.setRange(0, STEPS)
        self.bar.setTextVisible(False)  # the words below say it
        self.full_row(self.bar)
        self.status, self.warning = HelpText(live=True), WarningText()
        self.full_row(self.status)
        self.full_row(self.warning)
        self.action, self.cancel, self.not_now = QPushButton(t("Download")), QPushButton(t("Cancel")), QPushButton(t("Not now"))
        self.row("", self.action, self.cancel, self.not_now)
        self.action.clicked.connect(self._act)
        self.cancel.clicked.connect(self._cancel)
        self.not_now.clicked.connect(self.close)
        esc_presses(self, self.not_now)  # hidden while it downloads
        self._progressed.connect(self._show_progress)
        self._unpacking.connect(self._show_unpacking)
        self._finished.connect(self._show_result)

    def ask(self, needed: ModelNotReady) -> None:
        """A speech model is needed and not usable: offer to download it."""
        self.open(needed.failing, needed.spec)

    def set_running(self, running: bool) -> None:
        self._running = running

    def hold(self, on: bool) -> None:
        """The settings window is copying the models to another folder: no download and no other choice meanwhile."""
        self.action.setEnabled(not on)
        self.folder_choice.set_enabled(not on)

    def reflect(self, section: str, key: str, value) -> None:
        """Another folder for the models, chosen here or in the settings, and saved: look there."""
        if (section, key) == ("speech_models", "folder"):
            self.folder_choice.reflect(value)
            if self.isVisible() and not self._working:
                self._replan()
                if self._complete:  # the model was there already
                    self.ready.emit()

    def open(self, failing=(), spec: ModelSpec | None = None) -> None:
        """Shown with the model as it is now (None: the default one); while one downloads, only brought forward."""
        if not self._working:
            self._failing, self._spec = set(failing), spec or models.load_model_spec()
            self._replan()
            self.action.setFocus()
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        self._stop.set()  # closing stops a download, as Cancel does; what arrived is kept
        self.folder_choice.stop()
        super().closeEvent(event)
        if not self._complete:
            self.declined.emit()

    def _replan(self) -> None:
        plan = self._plan = self._planner(self._spec, failing=self._failing)
        if self._for_screen:
            self.setWindowTitle(t("Screen reading - {app}", app=APP_NAME))
            self.why.say(t("Reading text from the screen happens on this PC, so the picture never leaves it. That needs "
                           "a small model, downloaded once. Nothing is downloaded until you click Download."))
        elif self._for_voice:
            self.setWindowTitle(t("Natural English voice - {app}", app=APP_NAME))
            self.why.say(t("The voice that reads an English lookup aloud runs on this PC, so the text never leaves it. It is "
                           "downloaded once. Nothing is downloaded until you click Download."))
        else:
            self.setWindowTitle(t("Speech model - {app}", app=APP_NAME))
            self.why.say(t("Subtitles are recognized on this PC, so what you hear and say never leaves it. That needs a "
                           "speech model, downloaded once. Nothing is downloaded until you click Download."))
        if self._spec.languages:
            self.purpose.say(t("This one recognizes other languages than English and Chinese, and finds out which one "
                               "is spoken."))
        else:  # a re-read model says which languages; the default one, nothing
            self.purpose.say(t("This one recognizes {languages}.", languages=heard(self._spec)) if self._spec.vad else "")
        self.model.setText(plan.name)
        self.source.setText(plan.source)
        self.folder.setText(str(plan.folder))
        self.bar.setHidden(True)
        self.cancel.setHidden(True)
        self.not_now.setHidden(False)
        self.action.setHidden(False)
        self._complete = not plan.needed
        if self._complete:
            self.size.setText(t("Already downloaded"))
            self._say(self._with_old(self._in_place(downloaded=False)), [], t("Close"))
        else:
            self.size.setText(megabytes(plan.bytes_left))
            self._say("", [] if plan.room else [no_room(plan)], t("Download") if plan.room else t("Retry"))

    @property
    def _for_screen(self) -> bool:
        return self._spec.kind == "text_reader"

    @property
    def _for_voice(self) -> bool:
        return self._spec.kind == "voice"

    def _in_place(self, downloaded: bool) -> str:
        """What the user can do now that the model is there."""
        if self._for_screen:
            return t("The model is in place: look up from the screen again.")
        if self._for_voice:
            return t("The voice is in place: it reads the next English lookup.")
        if downloaded:
            return t("The speech model is downloaded and checked.") if self._running else \
                t("The speech model is downloaded and checked: press Start to begin.")
        return t("The speech model is in place.") if self._running else \
            t("The speech model is in place: press Start to begin.")

    def _with_old(self, text: str) -> str:
        """Once the model is in place, the folder of the one it replaced may go; only the user deletes it."""
        if self._plan.old is None:
            return text
        folder, size = self._plan.old
        return f"{text} " + t("The earlier speech model in {folder} ({size}) is no longer used: you can delete that "
                              "folder.", folder=folder, size=megabytes(size))

    def _say(self, status: str, problems: list[str], action: str) -> None:
        self.status.say(status)
        self.warning.say(problems)
        self.action.setText(action)

    def _act(self) -> None:
        if self._complete:
            self.close()
            return
        self._replan()  # the disk may have room now, or a file may have arrived meanwhile
        if self._plan.needed and self._plan.room:
            self._start(self._plan)

    def _start(self, plan: DownloadPlan) -> None:
        self._working = True
        self.working.emit(True)
        self.folder_choice.set_enabled(False)
        self._stop.clear()
        self.action.setHidden(True)
        self.not_now.setHidden(True)
        self.cancel.setHidden(False)
        self.cancel.setEnabled(True)
        self.bar.setHidden(False)
        self.bar.setValue(0)
        self.status.say(t("Downloading {size} ...", size=megabytes(plan.bytes_left)))
        self._runner(partial(self._download, plan))

    def _download(self, plan: DownloadPlan) -> None:
        """The download thread: never touches a widget, only emits."""
        try:
            left = model_download.run(plan, self._opener, progress=self._progressed.emit,
                                      cancelled=self._stop.is_set, pause=self._pause, unpacking=self._unpacking.emit)
        except pinned.Cancelled:
            left = None
        except Exception as error:  # never a window left waiting for an end that never comes
            left = [t("The download stopped: {error}", error=error)]
        self._finished.emit(left)

    def _cancel(self) -> None:
        self._stop.set()
        self.cancel.setEnabled(False)

    def _show_progress(self, done: int, total: int) -> None:
        self.bar.setValue(done * STEPS // total if total else STEPS)
        self.status.say(t("{done} of {total}", done=megabytes(done), total=megabytes(total)))

    def _show_unpacking(self) -> None:
        self.status.say(t("Unpacking ..."))

    def _show_result(self, left) -> None:
        self._working = False
        self.working.emit(False)
        self.folder_choice.set_enabled(True)
        self.cancel.setHidden(True)
        self.not_now.setHidden(False)
        self.action.setHidden(False)
        if left is None:
            self._say(t("Download stopped. What arrived is kept: Download continues from there."), [], t("Download"))
            return
        # a wrong file is fetched again only while a try leaves it unfinished
        self._failing = {name for name in self._failing if any(problem.startswith(f"{name}: ") for problem in left)}
        if left:
            dropped = [problem for problem in left if pinned.DOWNLOAD_FAILED in problem]
            deleted = [problem for problem in left if pinned.DOWNLOAD_FAILED not in problem]
            hints = [hint for hint, found in ((t("What arrived is kept: Retry continues from there."), dropped),
                                               (t("A file that does not match its checksum is deleted: Retry downloads "
                                                  "it again."), deleted)) if found]
            # one plain sentence for the network, its first detail kept for whoever helps
            network = [t("The connection dropped {attempts} times in a row: check that this PC is online, then Retry. "
                         "Details: {detail}", attempts=ATTEMPTS, detail=dropped[0])] if dropped else []
            self._say(" ".join(hints), deleted + network, t("Retry"))
            return
        self._complete = True
        self.bar.setValue(STEPS)
        self.not_now.setHidden(True)
        self._say(self._with_old(self._in_place(downloaded=True)), [], t("Close"))
        self.ready.emit()
