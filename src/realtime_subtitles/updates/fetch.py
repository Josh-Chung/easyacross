"""Fetching an installer and trusting it: the signature, the size, the fingerprint (docs/app-updates.md F3, F4)."""

import time
from pathlib import Path
from typing import Callable

from realtime_subtitles.app.model_download import ATTEMPTS, PAUSE_SECONDS, disk_free, megabytes
from realtime_subtitles.infra import pinned
from realtime_subtitles.infra.pinned import PinnedFile
from realtime_subtitles.infra.wording import t
from realtime_subtitles.updates import signature
from realtime_subtitles.updates.releases import Release, ask

SIGNATURE_BYTES = 1000  # far more than one has
ROOM = 4  # the free space asked for, in installers: this one, and the program unpacked beside the old one


class NotUsable(Exception):
    """Why this version cannot be installed, in words for the user."""


def _pin(release: Release) -> PinnedFile:
    return PinnedFile(release.installer, release.url, release.size, release.sha256)


def _trust(release: Release, text: str) -> None:
    if not signature.is_ours(text, release.version, release.size, release.sha256):
        raise NotUsable(t("This version is not signed with a key this app knows. Ask the person who gave you EasyAcross "
                          "before you install it."))


def fetch(release: Release, folder: Path, progress: Callable[[int, int], None], cancelled: Callable[[], bool],
          opener=pinned.open_url, asker=ask, pause=time.sleep, free: Callable[[Path], int] = disk_free) -> Path:
    """The installer in folder, whole and ours. Raises NotUsable, or Cancelled when the user stopped it."""
    try:
        text = asker(release.signature_url, SIGNATURE_BYTES).decode("ascii", "replace")
    except OSError as error:
        raise NotUsable(_no_download(error)) from error
    _trust(release, text)
    if free(folder) < ROOM * release.size:
        raise NotUsable(t("Not enough free space: the update needs {needed}.", needed=megabytes(ROOM * release.size)))
    problems: list[str] = []
    for attempt in range(ATTEMPTS):
        if attempt:
            pause(PAUSE_SECONDS)
        try:
            problems = pinned.fetch([_pin(release)], folder, opener, resume=True, progress=progress, cancelled=cancelled)
        except OSError as error:  # the folder itself
            raise NotUsable(_no_download(error)) from error
        if not problems or pinned.DOWNLOAD_FAILED not in problems[0]:
            break
    if problems and pinned.DOWNLOAD_FAILED in problems[0]:
        raise NotUsable(_no_download(problems[0]))
    if problems:  # pinned.fetch has deleted it
        raise NotUsable(t("The downloaded file is not the released one, so it was deleted and not run. Try again later."))
    (folder / (release.installer + signature.SUFFIX)).write_text(text, encoding="ascii", errors="replace")
    return folder / release.installer


def check_again(release: Release, folder: Path) -> None:
    """Just before it runs: an update may have waited for the end of a session. Raises NotUsable."""
    try:
        _trust(release, (folder / (release.installer + signature.SUFFIX)).read_text(encoding="ascii", errors="replace"))
        wrong = pinned.problem(_pin(release), folder / release.installer)
    except OSError as error:
        wrong = str(error)
    if wrong:
        (folder / release.installer).unlink(missing_ok=True)
        raise NotUsable(t("The downloaded file is not the released one, so it was deleted and not run. Try again later."))


def _no_download(error) -> str:
    return t("The download failed. Check the internet connection and try again. ({error})", error=error)
