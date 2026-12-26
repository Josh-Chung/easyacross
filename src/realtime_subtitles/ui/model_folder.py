"""Choosing where the speech models are kept (issue #2, docs/more-languages-prd.md F14): two buttons and what they say.

The Languages page and the download window both show them. A new folder
counts only once the models this PC already has are in it: they are copied
on a thread of their own, with the progress in words and Cancel beside it,
and a copy that fails or is stopped changes nothing (app/model_folder.py).
"""

from functools import partial
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QFileDialog, QPushButton

from realtime_subtitles.app import model_folder
from realtime_subtitles.app.model_download import disk_free, megabytes
from realtime_subtitles.infra.pinned import Cancelled
from realtime_subtitles.infra.wording import t
from realtime_subtitles.output.save_folder import in_onedrive
from realtime_subtitles.recognition import models
from realtime_subtitles.ui.settings_parts import HelpText, Page, WarningText, start_thread


def _ask_folder(current: str) -> str | None:
    return QFileDialog.getExistingDirectory(None, t("Choose the folder for the speech models"), current) or None


class ModelFolder(QObject):
    """The rows it adds to a page, and the change they make."""

    chosen = Signal(str)  # the setting's new value, "" for the default folder; the models are there
    busy = Signal(bool)  # models are being copied
    _progressed = Signal(object, object)  # from the copying thread; object: a byte count can pass 2 GB
    _finished = Signal(str, str, object)  # the setting, the folder before, the problems left or None when stopped

    def __init__(self, page: Page, folder: str, pick_folder: Callable[[str], str | None] | None = None,
                 runner: Callable = start_thread, free: Callable[[Path], int] = disk_free):
        super().__init__(page)
        self._folder, self._pick_folder, self._runner, self._free = folder, pick_folder or _ask_folder, runner, free
        self._stop = False
        self.browse_button, self.default_button = QPushButton(t("Browse...")), QPushButton(t("Default folder"))
        self.cancel_button = QPushButton(t("Cancel"))
        page.row("", self.browse_button, self.default_button, self.cancel_button)
        self.note, self.warning = HelpText(), WarningText()
        page.full_row(self.note)
        page.full_row(self.warning)
        self.cancel_button.setHidden(True)
        self.browse_button.clicked.connect(self._browse)
        self.default_button.clicked.connect(lambda: self._choose(""))
        self.cancel_button.clicked.connect(self._cancel)
        self._progressed.connect(self._show_progress)
        self._finished.connect(self._show_result)

    @property
    def root(self) -> Path:
        """The folder the models are in now."""
        return Path(self._folder) if self._folder else models.default_root()

    def reflect(self, folder: str) -> None:
        self._folder = folder

    def set_enabled(self, on: bool) -> None:
        """Off while the other window downloads a model into the folder, or copies the models out of it."""
        self.browse_button.setEnabled(on)
        self.default_button.setEnabled(on)

    def _browse(self) -> None:
        if picked := self._pick_folder(str(self.root)):
            self._choose(str(model_folder.chosen_root(picked)))

    def _choose(self, folder: str) -> None:
        self.note.say("")
        self.warning.say([])
        old, new = self.root, Path(folder) if folder else models.default_root()
        if new == old:
            return
        if problem := model_folder.usable(new):
            self.warning.say([problem])
            return
        specs = model_folder.to_copy(old, new)
        needed, free = model_folder.size_of(specs), self._free(new)
        if needed > free:
            self.warning.say([t("Not enough free space for the speech model in {folder}: it needs {needed}, and {free} is "
                                "free.", folder=new, needed=megabytes(needed), free=megabytes(free))])
        elif specs:
            self._stop = False
            self._show_copying(True)
            self._runner(partial(self._copy, specs, old, new, folder))
        else:
            self._take(folder, old, moved=False)

    def _copy(self, specs, old: Path, new: Path, folder: str) -> None:
        """The copying thread: never touches a widget, only emits."""
        try:
            left = model_folder.copy(specs, old, new, self._progressed.emit, lambda: self._stop)
        except Cancelled:
            left = None
        except Exception as error:  # never a page left waiting for an end that never comes
            left = [str(error)]
        self._finished.emit(folder, str(old), left)

    def stop(self) -> None:
        """Stop a copy, if one is going on; the folder stays as it was."""
        self._stop = True

    def _cancel(self) -> None:
        self.stop()
        self.cancel_button.setEnabled(False)

    def _show_copying(self, on: bool) -> None:
        self.set_enabled(not on)
        self.cancel_button.setHidden(not on)
        self.cancel_button.setEnabled(on)
        self.busy.emit(on)

    def _show_progress(self, done: int, whole: int) -> None:
        self.note.say(t("Copying the speech models: {done} of {total}", done=megabytes(done), total=megabytes(whole)))

    def _show_result(self, folder: str, old: str, left: list[str] | None) -> None:
        self._show_copying(False)
        self.note.say("")
        if left is None:
            self.note.say(t("Copying stopped: the folder is not changed."))
        elif left:
            self.warning.say([t("The folder is not changed, because copying failed: {problem}", problem="; ".join(left))])
        else:
            self._take(folder, Path(old), moved=True)

    def _take(self, folder: str, old: Path, moved: bool) -> None:
        self._folder = folder
        if moved:
            self.note.say(t("The speech models are in the new folder. Those in {folder} are no longer used: you can delete "
                            "them.", folder=old))
        self.warning.say([t("This folder is inside OneDrive, which uploads the speech models and may remove them from this "
                            "PC. Choose a local folder.")] if in_onedrive(self.root) else [])
        self.chosen.emit(folder)
