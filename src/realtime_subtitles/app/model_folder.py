"""Where the speech models are kept: the user's own choice of folder (issue #2, docs/more-languages-prd.md F14).

By default they sit in the data folder. A model is hundreds of megabytes, so
a full or slow drive is a reason to choose another place: from a slow USB
drive one model took over two minutes to load, from the PC's own disk four
seconds. The choice holds only the models; recordings, logs and settings stay.

The app's models that are already on this PC are copied to the new folder
and checked there, and only then does the app use it, so no choice can leave
it without a model it had. The old files stay: only the user deletes files.
Uninstalling removes the models the app put in a chosen folder, file by file
(remove_models), since that folder may hold other things of the user's.
"""

import hashlib
import os
from pathlib import Path
from typing import Callable

from realtime_subtitles.infra.pinned import CHUNK, PART, Cancelled, PinnedFile
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.models import ModelSpec


def chosen_root(folder: str) -> Path:
    """The folder a pick means. Someone who picks a whole data folder, such as a copied one, means the models inside."""
    picked = Path(folder)
    inside = picked / models.MODELS
    holds = lambda root: any((root / spec.key).is_dir() for spec in models.app_models())
    return inside if holds(inside) and not holds(picked) else picked


def to_copy(old: Path, new: Path) -> list[ModelSpec]:
    """The app's models that are whole in old and not in new: a quick look, by size."""
    return [spec for spec in models.app_models()
            if not models.quick_check(spec, old / spec.key) and models.quick_check(spec, new / spec.key)]


def size_of(specs: list[ModelSpec]) -> int:
    return sum(file.size for spec in specs for file in models.installed_files(spec))


def usable(folder: Path) -> str | None:
    """Why the models cannot be kept in folder, or None; the folder is made if it is not there."""
    probe = folder / f"write-test-{os.getpid()}.tmp"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as error:
        return t("The speech models cannot be kept in {folder}: {problem}", folder=folder, problem=error.strerror or error)
    return None


def copy(specs: list[ModelSpec], old: Path, new: Path, progress: Callable[[int, int], None] | None = None,
         cancelled: Callable[[], bool] = lambda: False) -> list[str]:
    """Copy the models, checking each file against its pin; the problems found, empty when every copy matches.

    A file is written beside its place and moved there once it matches, so a
    stopped or failed copy leaves nothing that looks like a model."""
    done, whole = 0, size_of(specs)
    for spec in specs:
        (new / spec.key).mkdir(parents=True, exist_ok=True)
        for file in models.installed_files(spec):
            part = new / spec.key / (file.name + PART)
            try:
                done = _copy_file(old / spec.key / file.name, part, file, done, whole, progress, cancelled)
                os.replace(part, new / spec.key / file.name)
            except ValueError as wrong:
                part.unlink(missing_ok=True)
                return [str(wrong)]
            except OSError as error:
                part.unlink(missing_ok=True)
                return [f"{file.name}: {error.strerror or error}"]
            except Cancelled:
                part.unlink(missing_ok=True)
                raise
    return []


def remove_models() -> int:
    """--remove-models, which the uninstaller runs (PK2): the app's own model files leave the chosen folder.

    0 when nothing is left."""
    return int(not all([remove_model(spec) for spec in models.app_models()]))


def remove_model(spec: ModelSpec) -> bool:
    """Only files with the model's pinned names go, then its folder if it is empty; whether all of them did."""
    folder = models.model_dir(spec)
    names = {file.name for file in (*models.installed_files(spec), *models.download_files(spec))}
    try:
        for name in names:
            (folder / name).unlink(missing_ok=True)
            (folder / (name + PART)).unlink(missing_ok=True)
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    except OSError:
        return False
    return True


def _copy_file(source: Path, part: Path, file: PinnedFile, done: int, whole: int, progress, cancelled) -> int:
    """Bytes copied so far, over all files."""
    digest = hashlib.sha256()
    with source.open("rb") as reading, part.open("wb") as writing:
        while block := reading.read(CHUNK):
            if cancelled():
                raise Cancelled
            digest.update(block)
            writing.write(block)
            done += len(block)
            if progress:
                progress(done, whole)
    if digest.hexdigest() != file.sha256:
        raise ValueError(f"{file.name}: SHA-256 does not match its pin")
    return done
