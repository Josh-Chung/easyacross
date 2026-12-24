"""The first-run download of the speech model (packaging-and-release.md PK3, RE5).

The app's speech model is never bundled: it is downloaded once into the
user's models folder from its publisher, at the pinned revision, and every
file is checked against its SHA-256 pin before it is used. The plan says
what is still missing, how many MB that is, and whether the disk has room,
before anything starts. A download cut off by the network keeps what
arrived, and the next try continues from there; a dropped connection is
tried again by itself, three tries in all as for translation (TR8), before
anyone is asked. A file that fails its check is deleted and never tried
again by itself: the next try is the user's.

A model published as one archive (the small X-ASR) is downloaded as that,
checked, unpacked into the model's folder, and the archive removed. Stopped
while unpacking, the archive stays, so nothing is downloaded twice.

A model the app re-reads needs a helper model, the voice detector: one plan
fetches it first, into its own folder, so one Download gets both.

--download-model runs it from the command line for the default model (the
clean-sandbox gate uses it); the download window
(ui/model_download_window.py) runs the same plan with a progress bar.
"""

import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from realtime_subtitles.infra import pinned
from realtime_subtitles.infra.pinned import PinnedFile
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.models import ModelSpec

ATTEMPTS = 3
PAUSE_SECONDS = 2  # between tries, so a proxy that dropped a connection can recover


class ModelNotReady(FileNotFoundError):
    """A speech model is missing or wrong: the download window offers to fetch it."""

    def __init__(self, spec: ModelSpec, folder: Path, problems: list[str]):
        super().__init__(t("the speech model in {folder} is not usable: {problems}", folder=folder,
                           problems="; ".join(problems)))
        self.spec = spec
        self.failing = {problem.split(": ", 1)[0] for problem in problems}  # each problem starts with its file's name


@dataclass(frozen=True)
class DownloadPlan:
    name: str
    source: str
    folder: Path
    files: tuple[PinnedFile, ...]  # the files still to fetch
    bytes_left: int
    free_bytes: int
    inside: dict[str, PinnedFile] = field(default_factory=dict)  # files to take out of the archive, by path inside it
    old: tuple[Path, int] | None = None  # the folder, and its size, of the model this one replaced; never deleted by the app
    helpers: tuple["DownloadPlan", ...] = ()  # the helper models it still needs, fetched first; bytes_left counts them

    @property
    def needed(self) -> bool:
        return bool(self.files) or any(helper.needed for helper in self.helpers)

    @property
    def bytes_needed(self) -> int:
        """On the disk, while the archive and what came out of it are both there."""
        return self.bytes_left + sum(file.size for plan in (self, *self.helpers) for file in plan.inside.values())

    @property
    def room(self) -> bool:
        return self.free_bytes >= self.bytes_needed


def megabytes(count: int) -> str:
    """Bytes as the MB people read on download pages: 614,596,718 -> "615 MB"."""
    return f"{count / 1_000_000:,.0f} MB"


def disk_free(folder: Path) -> int:
    """Free bytes on the drive the folder is (or will be) on; 0 when the drive is not there (a USB drive unplugged)."""
    while not folder.exists() and folder.parent != folder:
        folder = folder.parent
    try:
        return shutil.disk_usage(folder).free
    except OSError:
        return 0


def replaced(spec: ModelSpec) -> tuple[Path, int] | None:
    """The folder of the model this one took the place of, and its size, while it is still on this PC."""
    if not spec.replaces:
        return None
    folder = models.model_dir(models.load_model_spec(spec.replaces))
    size = sum(path.stat().st_size for path in folder.glob("*") if path.is_file())
    return (folder, size) if size else None


def _bytes_left(file: PinnedFile, folder: Path) -> int:
    whole = folder / file.name
    if whole.is_file() and whole.stat().st_size == file.size:  # an archive whose unpacking was stopped
        return 0
    return file.size - min(pinned.part_bytes(file, folder), file.size)


def plan_download(spec: ModelSpec | None = None, folder: Path | None = None, failing=(),
                  free: Callable[[Path], int] = disk_free) -> DownloadPlan:
    """What the model still needs. A quick look, by size, which needs no reading of the files;
    failing names files a full check already found wrong, though their size is right."""
    spec = spec or models.load_model_spec()
    folder = folder or models.model_dir(spec)
    helpers = tuple(plan for helper in models.with_helpers(spec)[1:]
                    if (plan := plan_download(helper, models.model_dir(helper), failing, free)).needed)
    others = sum(helper.bytes_left for helper in helpers)
    wrong = set(failing) | {problem.split(": ", 1)[0] for problem in models.quick_check(spec, folder)}
    inside = {path: file for path, file in models.archived_files(spec).items() if file.name in wrong}
    if inside:
        (archive,) = models.download_files(spec)
        return DownloadPlan(spec.name, spec.source, folder, (archive,), _bytes_left(archive, folder) + others, free(folder),
                            inside, replaced(spec), helpers)
    todo = tuple(file for file in models.download_files(spec) if file.name in wrong)
    left = sum(file.size - min(pinned.part_bytes(file, folder), file.size) for file in todo)
    return DownloadPlan(spec.name, spec.source, folder, todo, left + others, free(folder), old=replaced(spec), helpers=helpers)


def no_room(plan: DownloadPlan) -> str:
    return t("Not enough free space for the speech model in {folder}: it needs {needed}, and {free} is free.",
             folder=plan.folder, needed=megabytes(plan.bytes_needed), free=megabytes(plan.free_bytes))


def run(plan: DownloadPlan, opener=pinned.open_url, progress=None, cancelled=None, pause=time.sleep,
        unpacking=None) -> list[str]:
    """Fetch the plan's files, its helpers' first, resuming any part; the problems left, empty when all match their pins.

    progress(done, total) counts over the whole plan, across tries. unpacking()
    is called once an archive has arrived and is being taken apart.
    """
    plans = (*plan.helpers, plan)
    whole, before, problems = sum(file.size for one in plans for file in one.files), 0, []
    for one in plans:
        tell = (lambda done, total, before=before: progress(before + done, whole)) if progress else None
        problems += _run_one(one, opener, tell, cancelled, pause, unpacking)
        before += sum(file.size for file in one.files)
    return problems


def _run_one(plan: DownloadPlan, opener, progress, cancelled, pause, unpacking) -> list[str]:
    files, settled = list(plan.files), []
    whole = sum(file.size for file in files)
    for attempt in range(ATTEMPTS):
        if attempt:
            pause(PAUSE_SECONDS)
        others = whole - sum(file.size for file in files)  # files finished, or settled, in earlier tries
        tell = (lambda done, total, others=others: progress(others + done, whole)) if progress else None
        left = pinned.fetch(files, plan.folder, opener, resume=True, progress=tell, cancelled=cancelled)
        dropped = [problem for problem in left if pinned.DOWNLOAD_FAILED in problem]
        settled += [problem for problem in left if pinned.DOWNLOAD_FAILED not in problem]
        files = [file for file in files if any(problem.startswith(f"{file.name}: ") for problem in dropped)]
        if not files:
            break
    if settled or dropped or not plan.inside:
        return settled + dropped
    if unpacking:
        unpacking()
    archive = plan.folder / plan.files[0].name
    try:
        left = pinned.unpack(archive, plan.inside, plan.folder, cancelled)
    except OSError as error:  # the disk: the archive itself matched its pin
        return [f"{archive.name}: {error}"]
    archive.unlink()
    return left


def download_command(spec: ModelSpec | None = None, folder: Path | None = None, out=sys.stdout,
                     opener=pinned.open_url, free: Callable[[Path], int] = disk_free) -> int:
    """--download-model: the plan, a line every tenth, then the result; 0 when every file matches its pin."""
    spec = spec or models.load_model_spec()
    folder = folder or models.model_dir(spec)
    wrong = {file.name for file in pinned.failing(models.installed_files(spec), folder)}  # a full check: time is no issue here
    plan = plan_download(spec, folder, failing=wrong, free=free)
    if not plan.needed:
        print(f"The speech model is in place and checked: {folder}", file=out)
        return 0
    if not plan.room:
        print(no_room(plan), file=out)
        return 1
    print(f"Downloading {plan.name} ({megabytes(plan.bytes_left)}) from {plan.source} into {folder}", file=out, flush=True)
    shown = [-1]

    def tenths(done: int, total: int) -> None:
        tenth = done * 10 // total if total else 10
        if tenth > shown[0]:
            shown[0] = tenth
            print(f"  {tenth * 10}% ({megabytes(done)} of {megabytes(total)})", file=out, flush=True)

    left = run(plan, opener, progress=tenths, unpacking=lambda: print("Unpacking ...", file=out, flush=True))
    for problem in left:
        print(problem, file=out)
    if left:
        print("Run the same command again: it continues where it stopped.", file=out)
        return 1
    print("Done: every file matches its SHA-256 pin.", file=out)
    return 0
