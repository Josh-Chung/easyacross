"""The Languages page: the speech models on this PC, and the folder they are kept in (issue #2, PRD F9 and F14)."""

import copy

import pytest

from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.recognition import models
from realtime_subtitles.ui import model_folder, settings_languages
from realtime_subtitles.ui.settings_languages import LanguagesPage
from tests.app.test_model_folder import ONE, TWO, files_in, put, two_models  # noqa: F401 -- a fixture


@pytest.fixture
def make(qapp, two_models, monkeypatch):  # noqa: F811
    monkeypatch.setattr(models, "recognizers", lambda: [ONE, TWO])
    monkeypatch.setattr(settings_languages, "heard", lambda spec: spec.key)
    made = []

    def make(*picks, folder="", free=10**9, runner=lambda work: work()):
        settings, picks = copy.deepcopy(load_defaults()), list(picks)
        settings["speech_models"]["folder"] = str(folder)
        page = LanguagesPage(settings, pick_folder=lambda current: page.asked.append(current) or (picks.pop(0) if picks else None))
        page.asked, page.changes, page.folder._runner, page.folder._free = [], [], runner, lambda path: free
        page.changed.connect(lambda *change: page.changes.append(change))
        made.append(page)
        return page

    yield make
    for page in made:
        page.deleteLater()


def test_each_model_says_its_size_and_whether_it_is_on_this_pc(make, two_models):  # noqa: F811
    put(two_models, ONE)
    page = make()
    assert [state.text() for state in page.states] == ["Downloaded (0 MB)", "Not downloaded (0 MB)"]
    assert page.folder_path.toolTip() == str(two_models)
    put(two_models, TWO)  # downloaded meanwhile
    page.show()
    assert page.states[1].text() == "Downloaded (0 MB)"
    page.close()


def test_a_new_folder_gets_the_models_first_and_then_the_setting_changes(make, two_models, tmp_path):  # noqa: F811
    put(two_models, ONE, TWO)
    page, new = make(str(tmp_path / "fast").replace("\\", "/")), tmp_path / "fast"  # Qt's dialog answers with slashes
    page.folder.chosen.connect(lambda folder: page.changes.append(len(files_in(new))))
    page.folder.browse_button.click()
    assert page.asked == [str(two_models)]
    assert page.changes == [("speech_models", "folder", str(new)), 8] and len(files_in(two_models)) == 8
    assert page.folder_path.toolTip() == str(new) and str(two_models) in page.folder.note.text()
    assert "you can delete them" in page.folder.note.text() and page.folder.warning.isHidden()


def test_a_folder_that_has_the_models_already_is_used_at_once(make, two_models, tmp_path):  # noqa: F811
    put(two_models, ONE)
    put(tmp_path / "other" / "models", ONE)
    page = make(str(tmp_path / "other"), runner=lambda work: pytest.fail("nothing to copy"))
    page.folder.browse_button.click()
    assert page.changes == [("speech_models", "folder", str(tmp_path / "other" / "models"))]


def test_default_folder_brings_them_back(make, two_models, tmp_path):  # noqa: F811
    put(tmp_path / "chosen", ONE)
    page = make(folder=tmp_path / "chosen")
    page.folder.default_button.click()
    assert page.changes == [("speech_models", "folder", "")] and models.check_files(ONE, two_models / "one") == []


def test_no_pick_the_same_folder_and_a_full_drive_change_nothing(make, two_models, tmp_path):  # noqa: F811
    put(two_models, ONE)
    page = make(None, str(two_models), str(tmp_path / "full"), free=999)
    for _ in range(3):
        page.folder.browse_button.click()
    assert page.changes == [] and "Not enough free space" in page.folder.warning.text()
    assert files_in(tmp_path / "full") == []


def test_a_copy_that_fails_changes_nothing_and_says_why(make, two_models, tmp_path):  # noqa: F811
    put(two_models, ONE)
    (two_models / "one" / "joiner.bin").write_bytes(b"x" * 150)
    page = make(str(tmp_path / "new"))
    page.folder.browse_button.click()
    assert page.changes == [] and "joiner.bin" in page.folder.warning.text()
    assert page.folder.browse_button.isEnabled() and page.folder_path.toolTip() == str(two_models)


def test_cancel_stops_the_copy_and_the_folder_stays(make, two_models, tmp_path):  # noqa: F811
    put(two_models, ONE)
    works = []
    page = make(str(tmp_path / "new"), runner=works.append)
    page.folder.browse_button.click()
    assert not page.folder.cancel_button.isHidden() and not page.folder.browse_button.isEnabled()
    page.folder.cancel_button.click()
    works.pop()()
    assert page.changes == [] and "Copying stopped" in page.folder.note.text()
    assert page.folder.cancel_button.isHidden() and page.folder.browse_button.isEnabled()


def test_a_folder_in_onedrive_is_warned_about(make, two_models, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(model_folder, "in_onedrive", lambda folder: True)
    page = make(str(tmp_path / "new"))
    page.folder.browse_button.click()
    assert page.changes and "OneDrive" in page.folder.warning.text()


def test_a_change_made_in_the_download_window_shows_here_without_being_said_back(make, two_models, tmp_path):  # noqa: F811
    page = make()
    put(tmp_path / "new", TWO)
    page.reflect("speech_models", "folder", str(tmp_path / "new"))
    assert page.folder_path.toolTip() == str(tmp_path / "new") and page.changes == []
    assert [state.text()[:3] for state in page.states] == ["Not", "Dow"]


def test_the_real_models_each_say_the_languages_they_hear_and_count_their_voice_detector(qapp, monkeypatch, tmp_path):
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    page = LanguagesPage(copy.deepcopy(load_defaults()))
    labels = [settings_languages.heard(spec) for spec in models.recognizers()]
    assert labels == ["English and Chinese", "Japanese and Korean", "European languages other than English", "Other languages"]
    assert [state.text() for state in page.states] == [
        "Not downloaded (134 MB)", "Not downloaded (240 MB)", "Not downloaded (489 MB)", "Not downloaded (682 MB)"]
    page.deleteLater()
