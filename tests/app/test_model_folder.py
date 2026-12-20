"""Choosing where the speech models are kept: copied, checked, and only then used (issue #2, PRD F14)."""

from dataclasses import replace

import pytest

from realtime_subtitles.app import main, model_folder
from realtime_subtitles.infra.pinned import Cancelled
from realtime_subtitles.infra.settings import save_setting
from realtime_subtitles.recognition import models
from tests.app.test_model_download import CONTENT, tiny_spec

ONE, TWO = (replace(tiny_spec(), key=key) for key in ("one", "two"))


def put(root, *specs):
    for spec in specs:
        (root / spec.key).mkdir(parents=True)
        for role, data in CONTENT.items():
            (root / spec.key / f"{role}.bin").write_bytes(data)


def files_in(folder):
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file())


@pytest.fixture
def two_models(monkeypatch, tmp_path):
    """An app with two tiny models, a data folder and settings of its own: never this PC's real models."""
    monkeypatch.setattr(models, "app_models", lambda: [ONE, TWO])
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))
    return models.default_root()


def test_the_models_are_copied_checked_and_the_old_ones_stay(two_models, tmp_path):
    put(two_models, ONE, TWO)
    new, steps = tmp_path / "new", []
    specs = model_folder.to_copy(two_models, new)
    assert specs == [ONE, TWO] and model_folder.size_of(specs) == 2000
    assert model_folder.copy(specs, two_models, new, lambda done, whole: steps.append((done, whole))) == []
    assert files_in(new) == files_in(two_models) and len(files_in(new)) == 8 and steps[-1] == (2000, 2000)
    assert models.check_files(ONE, new / "one") == models.check_files(TWO, new / "two") == []
    assert model_folder.to_copy(two_models, new) == []  # nothing is copied twice


def test_only_models_that_are_whole_on_this_pc_are_copied(two_models, tmp_path):
    put(two_models, ONE, TWO)
    (two_models / "two" / "joiner.bin").unlink()
    assert model_folder.to_copy(two_models, tmp_path / "new") == [ONE]


def test_a_file_that_does_not_match_its_pin_is_named_and_not_kept(two_models, tmp_path):
    put(two_models, ONE)
    (two_models / "one" / "joiner.bin").write_bytes(b"x" * len(CONTENT["joiner"]))  # the right size, other bytes
    (problem,) = model_folder.copy([ONE], two_models, tmp_path / "new")
    assert problem.startswith("joiner.bin: ") and files_in(tmp_path / "new") == ["one\\decoder.bin", "one\\encoder.bin"]


def test_a_drive_that_fails_while_copying_is_said_and_leaves_no_half_file(two_models, tmp_path):
    put(two_models, ONE)
    (two_models / "one" / "decoder.bin").unlink()  # gone between the look and the copy, as with an unplugged drive
    (problem,) = model_folder.copy([ONE], two_models, tmp_path / "new")
    assert problem.startswith("decoder.bin: ") and files_in(tmp_path / "new") == ["one\\encoder.bin"]


def test_a_stopped_copy_leaves_no_half_file(two_models, tmp_path):
    put(two_models, ONE)
    asked = iter([False, True])
    with pytest.raises(Cancelled):
        model_folder.copy([ONE], two_models, tmp_path / "new", cancelled=lambda: next(asked))
    assert files_in(tmp_path / "new") == ["one\\encoder.bin"]


def test_picking_a_whole_data_folder_means_the_models_inside_it(two_models, tmp_path):
    put(tmp_path / "copied data" / "models", ONE)
    assert model_folder.chosen_root(str(tmp_path / "copied data")) == tmp_path / "copied data" / "models"
    assert model_folder.chosen_root(str(tmp_path / "copied data" / "models")) == tmp_path / "copied data" / "models"
    assert model_folder.chosen_root(str(tmp_path / "empty")) == tmp_path / "empty"


def test_a_folder_that_cannot_be_written_is_said_and_a_usable_one_is_left_clean(tmp_path):
    (tmp_path / "a file").write_bytes(b"")
    assert str(tmp_path / "a file") in model_folder.usable(tmp_path / "a file")
    assert model_folder.usable(tmp_path / "new" / "deep") is None and list((tmp_path / "new" / "deep").iterdir()) == []


def test_uninstalling_removes_the_app_s_own_files_from_the_chosen_folder_and_nothing_else(two_models, tmp_path):
    chosen = tmp_path / "Downloads"
    save_setting("speech_models", "folder", str(chosen))
    put(chosen, ONE, TWO)
    (chosen / "one" / "encoder.bin.part").write_bytes(b"e")  # a cut-off download
    (chosen / "two" / "notes.txt").write_text("mine", encoding="utf-8")
    (chosen / "photo.jpg").write_bytes(b"mine")
    assert main.main(["--remove-models"]) == 0
    assert files_in(chosen) == ["photo.jpg", "two\\notes.txt"] and not (chosen / "one").exists()


def test_uninstalling_with_the_models_drive_unplugged_is_no_error(two_models, tmp_path):
    save_setting("speech_models", "folder", str(tmp_path / "unplugged"))
    assert main.main(["--remove-models"]) == 0
