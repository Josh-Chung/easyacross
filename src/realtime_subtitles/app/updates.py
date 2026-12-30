"""Updating the app: when to look, what to say, and the way to the installer (docs/app-updates.md F2, F4, F5).

Looks a minute after the start, then once an hour, and asks GitHub once a day
at most. A notice names a new version once, never during a session. Nothing is
downloaded until the user clicks. The check and the download run on threads of
their own and answer through queued signals; everything else is on the GUI
thread. An update that is ready during a session waits for its end.
"""

import threading
from datetime import date
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from realtime_subtitles.infra.log import log_event
from realtime_subtitles.infra.pinned import Cancelled
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui.settings_parts import start_thread
from realtime_subtitles.updates import install
from realtime_subtitles.updates.fetch import NotUsable, check_again, fetch
from realtime_subtitles.updates.kept import Kept, offered, time_to_check
from realtime_subtitles.updates.releases import LIST, Release, ask, numbers, read_list

FIRST_LOOK_MS, LOOK_MS = 60_000, 3_600_000
TELL_MS = 3_000  # after the start: the tray icon is there by then


class Updates(QObject):
    listed = Signal(object)  # the released versions, the newest first
    offer_changed = Signal(object)  # the version to offer, or None
    open_asked = Signal(object)  # a click on the notice: this version
    checking = Signal(bool)
    check_failed = Signal(str)  # after Check now only
    progressed = Signal(int, int)
    waiting = Signal(object)  # ready, and installed once the session stops
    stopped = Signal(str)  # the download ended without an update: why, or "" when the user stopped it
    leave = Signal()  # the installer is ready: the app closes now
    _answered = Signal(object, str, bool)  # from the check's thread: the versions or None, the error, asked by the user
    _fetched = Signal(object, str)  # from the download's thread: the version or None, and why not

    def __init__(self, settings: dict, kept: Kept, own: str, running: Callable[[], bool], say: Callable[[str], None],
                 today: Callable[[], date] = date.today, asker=ask, fetcher=fetch, runner=start_thread):
        super().__init__()
        self._settings, self._kept, self.own = settings, kept, own
        self._running, self._say, self._today = running, say, today
        self._ask, self._fetch, self._run = asker, fetcher, runner
        self.releases: list[Release] = kept.releases() if own else []
        self._stop, self._busy, self._checking = threading.Event(), False, False
        self._ready: Release | None = None  # downloaded, waiting for the session's end
        self._notice = self._last_said = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.look)
        self._answered.connect(self._on_answer)
        self._fetched.connect(self._on_fetched)

    @property
    def possible(self) -> bool:
        """The installed app only: a copy run from source or from another folder has nothing to update."""
        return bool(self.own)

    # --- the start ------------------------------------------------------------------------

    def start(self) -> None:
        if not self.possible:
            return
        self.listed.emit(self.releases)
        self.offer_changed.emit(self.offer())
        QTimer.singleShot(TELL_MS, self, self.tell_how_it_went)
        QTimer.singleShot(FIRST_LOOK_MS, self, self.look)
        self._timer.start(LOOK_MS)

    def close(self) -> None:
        self._timer.stop()
        self._stop.set()

    def tell_how_it_went(self) -> None:
        """After an update, or one that failed, the first thing said."""
        wanted, before = self._kept.version("installing"), self._kept.version("replaced")
        if not wanted:
            return
        self._kept.keep(installing="", replaced="")
        log_event("app_updated", done=int(wanted == self.own))
        if wanted != self.own:
            self._say(t("The update to {version} did not work, so EasyAcross is still {own}. Your settings are as they were. "
                        "Try again later, or download the installer from the version's page.", version=wanted, own=self.own))
            return
        install.clear()
        back = bool(before) and numbers(before) > numbers(self.own)
        if back:
            self._kept.keep(left=before)
        self._say(t("EasyAcross is back at {version}.", version=self.own) if back else
                  t("EasyAcross was updated to {version}.", version=self.own))

    # --- looking for a new version ----------------------------------------------------------

    def look(self) -> None:
        if time_to_check(self._settings["updates"]["tell"], self._kept.checked(), self._today()):
            self._check(by_user=False)
        else:
            self._tell()

    def check_now(self) -> None:
        self._check(by_user=True)

    def _check(self, by_user: bool) -> None:
        if self._checking or not self.possible:
            return
        self._checking = True
        self.checking.emit(True)
        self._run(lambda: self._ask_github(by_user))

    def _ask_github(self, by_user: bool) -> None:
        try:
            found, error = read_list(answer := self._ask(LIST)), ""
            self._kept.keep_releases(answer)
        except (OSError, ValueError) as problem:  # no internet, GitHub's limit, an answer that is no list
            found, error = None, str(problem) or type(problem).__name__
        self._answered.emit(found, error, by_user)

    def _on_answer(self, found: list[Release] | None, error: str, by_user: bool) -> None:
        self._checking = False
        self._kept.keep(checked=self._today().isoformat())  # a failed one too: tried again the next day
        if found is not None:
            self.releases = found
            self.listed.emit(found)
        log_event("updates_checked", versions=-1 if found is None else len(found))
        self.checking.emit(False)
        if found is None and by_user:
            self.check_failed.emit(t("The check failed. Check the internet connection and try again. ({error})", error=error))
        self._tell(by_user)

    def offer(self) -> Release | None:
        return offered(self.releases, self.own, self._kept) if self.possible else None

    def _tell(self, by_user: bool = False) -> None:
        release = self.offer()
        self.offer_changed.emit(release)
        if (release is None or by_user or self._running() or not self._settings["updates"]["tell"]
                or self._kept.version("told") == release.version):
            return
        self._kept.keep(told=release.version)
        self._notice = t("A new version is available: EasyAcross {version}. Click to see what is new.", version=release.version)
        self._say(self._notice)

    def said(self, text: str) -> None:
        """A notice the tray showed: a click belongs to the last one."""
        self._last_said = text

    def clicked(self) -> None:
        release = self.offer()
        if release and self._notice and self._last_said == self._notice:
            self.open_asked.emit(release)

    def skip(self, release: Release) -> None:
        self._kept.keep(skipped=release.version)
        self.offer_changed.emit(self.offer())

    # --- one version ------------------------------------------------------------------------

    def older(self, release: Release) -> bool:
        return bool(self.own) and numbers(release.version) < numbers(self.own)

    def install(self, release: Release) -> None:
        """The user clicked: download it, and hand over once no session runs."""
        if self._busy or not self.possible:
            return
        self._busy = True
        self._stop.clear()
        self._run(lambda: self._download(release))

    def cancel(self) -> None:
        """Stop the download, or no longer wait for the session's end; what arrived is kept for the next try."""
        self._stop.set()
        if self._ready is not None:
            self._ready, self._busy = None, False
            self.stopped.emit("")

    def _download(self, release: Release) -> None:
        try:
            self._fetch(release, install.folder(), self.progressed.emit, self._stop.is_set)
            self._fetched.emit(release, "")
        except Cancelled:
            self._fetched.emit(None, "")
        except NotUsable as problem:
            self._fetched.emit(None, str(problem))
        except Exception as error:  # never a window that waits for ever
            self._fetched.emit(None, t("The download failed. Check the internet connection and try again. ({error})", error=error))

    def _on_fetched(self, release: Release | None, problem: str) -> None:
        if release is None or self._stop.is_set():
            self._busy = False
            self.stopped.emit(problem)
        elif self._running():
            self._ready = release
            self.waiting.emit(release)
        else:
            self._hand_over(release)

    def session_changed(self, running: bool) -> None:
        if running:
            return
        if self._ready is not None:
            release, self._ready = self._ready, None
            self._hand_over(release)
        else:
            self._tell()

    def _hand_over(self, release: Release) -> None:
        self._busy = False
        try:
            check_again(release, install.folder())
            if self.older(release):
                install.copy_before_going_back()
        except NotUsable as problem:
            self.stopped.emit(str(problem))
            return
        except OSError as error:
            self.stopped.emit(t("Your settings and cards could not be copied, so nothing was changed. ({error})", error=error))
            return
        self._kept.keep(installing=release.version, replaced=self.own)
        self.leave.emit()
