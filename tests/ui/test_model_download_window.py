"""The first-run window (PK3): the size first, nothing fetched until asked; progress; refusal and retry."""

import io
from dataclasses import replace

import pytest

from realtime_subtitles.app.model_download import ModelNotReady, plan_download
from realtime_subtitles.infra import pinned
from realtime_subtitles.infra.settings import save_setting
from realtime_subtitles.recognition import models
from realtime_subtitles.ui.model_download_window import ModelDownloadWindow
from tests.app.test_model_download import (CONTENT, ArchiveServer, FakeServer, Flaky, plenty, tiny_archived_spec,
                                           tiny_spec)


@pytest.fixture
def make(qapp, tmp_path):
    made = []

    def make(server=None, spec=None, free=plenty, runner=lambda work: work(), failing=()):
        server = server or FakeServer()
        def planner(asked, failing=()):
            return plan_download(asked if spec is None and asked.languages else spec or tiny_spec(), tmp_path, failing, free)

        window = ModelDownloadWindow(planner=planner,
                                     opener=server, runner=runner, pause=lambda seconds: None)
        window.server, window.readies, window.declines = server, [], []
        window.ready.connect(lambda: window.readies.append(True))
        window.declined.connect(lambda: window.declines.append(True))
        window.open(failing)
        made.append(window)
        return window

    yield make
    for window in made:
        window.close()


def test_it_shows_the_model_its_size_its_source_and_its_folder_and_fetches_nothing_until_asked(make, tmp_path):
    window = make(spec=models.load_model_spec("x-asr-zh-en-480ms"))
    assert window.size.text() == "615 MB" and window.model.text() == "X-ASR-zh-en, streaming, 480 ms chunks"
    assert window.source.text() == "https://huggingface.co/GilgameshWind/X-ASR-zh-en" and window.folder.text() == str(tmp_path)
    assert window.action.text() == "Download" and window.action.isEnabled() and window.bar.isHidden()
    assert window.server.requests == []


def test_download_fills_the_bar_checks_every_file_and_says_the_model_is_ready(make, tmp_path):
    window = make()
    window.action.click()
    assert models.check_files(tiny_spec(), tmp_path) == []
    assert window.bar.value() == window.bar.maximum() and "checked: press Start" in window.status.text()
    assert window.readies == [True] and window.action.text() == "Close" and window.warning.isHidden()


def test_a_model_in_an_archive_says_it_is_being_unpacked(make, tmp_path):
    window, said = make(server=ArchiveServer(), spec=tiny_archived_spec()), []
    window._unpacking.connect(lambda: said.append(window.status.text()))
    window.action.click()
    assert "Unpacking" in said[0] and window.readies == [True] and models.check_files(tiny_archived_spec(), tmp_path) == []


def test_the_model_it_replaces_is_named_with_its_folder_and_size_once_this_one_is_in_place(make, monkeypatch, tmp_path):
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    old = models.model_dir(models.load_model_spec("x-asr-zh-en-480ms"))
    old.mkdir(parents=True)
    (old / "encoder-480ms.onnx").write_bytes(b"x" * 2_000_000)
    window = make(server=ArchiveServer(), spec=replace(tiny_archived_spec(), replaces="x-asr-zh-en-480ms"))
    assert "no longer used" not in window.status.text()  # still needed until the new one is there
    window.action.click()
    assert f"{old}" in window.status.text() and "2 MB" in window.status.text() and (old / "encoder-480ms.onnx").exists()


def test_a_file_with_the_wrong_checksum_is_refused_and_retry_fetches_it_again(make, tmp_path):
    window = make(server=FakeServer(broken={"joiner"}))
    window.action.click()
    assert "joiner.bin: SHA-256 does not match its pin" in window.warning.text() and not window.warning.isHidden()
    assert not (tmp_path / "joiner.bin").exists() and window.action.text() == "Retry" and window.readies == []
    window._opener = FakeServer()
    window.action.click()
    assert models.check_files(tiny_spec(), tmp_path) == [] and window.readies == [True]


def test_a_network_failure_keeps_what_arrived_and_retry_continues_from_there(make, tmp_path):
    window = make(server=Flaky(drops=99))
    window.action.click()
    assert "The connection dropped 3 times in a row" in window.warning.text() and "download failed" in window.warning.text()
    assert "continues" in window.status.text() and window.warning.text().count("Warning:") == 1
    assert window.action.text() == "Retry"
    window._opener = server = FakeServer()
    window.action.click()
    assert window.readies == [True] and len(server.requests) == 4


def test_a_disk_without_room_is_named_before_anything_is_fetched(make):
    window = make(free=lambda folder: 10)
    assert "Not enough free space" in window.warning.text() and not window.warning.isHidden()
    window.action.click()
    assert window.server.requests == [] and window.action.text() == "Retry"


def test_cancel_stops_the_download_and_keeps_what_arrived(make, tmp_path):
    class CancelsDuring(FakeServer):
        def __call__(self, url, offset):
            body, start = super().__call__(url, offset)
            window.cancel.click()  # pressed while the first file arrives
            return body, start

    window = make(server=CancelsDuring())
    window.action.click()
    assert "stopped" in window.status.text() and window.action.text() == "Download" and window.readies == []
    assert not any((tmp_path / f"{role}.bin").exists() for role in CONTENT)


def test_opening_it_again_while_it_downloads_only_brings_it_forward(make):
    pending = []
    window = make(runner=pending.append)
    window.action.click()
    assert window.action.isHidden() and window.cancel.isVisible() and not window.bar.isHidden()
    window.open({"tokens.bin"})  # a Start pressed meanwhile
    assert window.action.isHidden() and window.cancel.isVisible()
    pending[0]()
    assert window.readies == [True]


def test_a_model_already_in_place_is_ready_without_a_download(make, tmp_path):
    for role, data in CONTENT.items():
        (tmp_path / f"{role}.bin").write_bytes(data)
    window = make()
    assert "in place: press Start" in window.status.text() and window.action.text() == "Close"
    assert window.server.requests == [] and window.readies == []


def test_a_start_that_found_a_wrong_file_of_the_right_size_fetches_it_again(make, tmp_path):
    for role, data in CONTENT.items():
        (tmp_path / f"{role}.bin").write_bytes(data if role != "tokens" else b"x" * 50)
    window = make(failing={"tokens.bin"})
    assert window.action.text() == "Download"
    window.action.click()
    assert window.server.requests == [("tokens.bin", 0)] and models.check_files(tiny_spec(), tmp_path) == []
    assert not (tmp_path / f"tokens.bin{pinned.PART}").exists()


def test_the_model_of_other_languages_is_asked_for_by_name_and_says_what_it_is_for(make, tmp_path):
    """Issue #2, PRD F6: a spoken language whose model is not on this PC."""
    window, many = make(), models.for_spoken("ar")[0]
    assert window.purpose.isHidden()
    window.ask(ModelNotReady(many, tmp_path, ["tokens.txt: missing"]))
    assert window.model.text() == many.name and window.size.text() == "682 MB"
    assert "other languages" in window.purpose.text() and not window.purpose.isHidden()
    assert window.server.requests == []  # nothing is fetched until it is clicked


def test_a_re_read_model_says_which_languages_it_hears(make, tmp_path):
    window = make()
    window.ask(ModelNotReady(models.for_spoken("fr")[0], tmp_path, ["tokens.txt: missing"]))
    assert ">This one recognizes European languages other than English.<" in window.purpose.text()
    window.ask(ModelNotReady(models.for_spoken("ko")[0], tmp_path, ["tokens.txt: missing"]))
    assert ">This one recognizes Japanese and Korean.<" in window.purpose.text()


def test_not_now_and_closing_say_so_only_while_the_model_is_not_in_place(make):
    window = make()
    window.not_now.click()
    assert window.declines == [True]
    window.open()
    window.action.click()  # downloaded
    window.action.click()  # Close
    assert window.declines == [True] and window.readies == [True]


def test_during_a_session_no_start_is_asked_for(make):
    window = make()
    window.set_running(True)
    window.action.click()
    assert "downloaded and checked" in window.status.text() and "Start" not in window.status.text()


@pytest.fixture
def make_choosing(qapp, monkeypatch, tmp_path):
    """The window wired as the app wires it: a folder chosen is saved, and said back to every window."""
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))
    monkeypatch.setattr(models, "app_models", lambda: [tiny_spec()])
    made = []

    def make(pick, runner=lambda work: work()):
        window = ModelDownloadWindow(planner=lambda asked, failing=(): plan_download(tiny_spec(), None, failing, plenty),
                                     opener=FakeServer(), runner=runner, pause=lambda seconds: None,
                                     pick_folder=lambda current: str(pick))
        window.readies, window.busy = [], []
        window.ready.connect(lambda: window.readies.append(True))
        window.working.connect(window.busy.append)
        window.changed.connect(lambda *change: (save_setting(*change), window.reflect(*change)))
        window.open()
        made.append(window)
        return window

    yield make
    for window in made:
        window.close()


def test_another_folder_can_be_chosen_before_the_download(make_choosing, tmp_path):
    """Issue #2, PRD F14: a full C: drive is no reason to download there first."""
    window = make_choosing(tmp_path / "roomy")
    window.folder_choice.browse_button.click()
    model = tmp_path / "roomy" / tiny_spec().key
    assert window.folder.text() == str(model) and window.action.text() == "Download" and window.readies == []
    window.action.click()
    assert models.check_files(tiny_spec(), model) == [] and window.readies == [True] and window.busy == [True, False]
    assert not (tmp_path / "data" / "models" / tiny_spec().key).exists()


def test_choosing_a_folder_that_has_the_model_needs_no_download(make_choosing, tmp_path):
    model = tmp_path / "copied" / tiny_spec().key
    model.mkdir(parents=True)
    for role, data in CONTENT.items():
        (model / f"{role}.bin").write_bytes(data)
    window = make_choosing(tmp_path / "copied")
    window.folder_choice.browse_button.click()
    assert window.size.text() == "Already downloaded" and window.readies == [True]  # what waited for it goes on


def test_the_folder_stays_while_a_model_is_downloaded_or_the_settings_copy_them(make_choosing, tmp_path):
    works = []
    window = make_choosing(tmp_path / "other", runner=works.append)
    window.hold(True)
    assert not window.action.isEnabled() and not window.folder_choice.browse_button.isEnabled()
    window.hold(False)
    window.action.click()
    assert window.busy == [True] and not window.folder_choice.browse_button.isEnabled()
    works.pop()()
    assert window.busy == [True, False] and window.folder_choice.browse_button.isEnabled()


def test_closing_the_window_stops_a_copy_and_the_folder_stays(make_choosing, tmp_path):
    works, window = [], make_choosing(tmp_path / "other", runner=lambda work: works.append(work))
    window.action.click()
    works.pop()()  # downloaded into the data folder
    window.folder_choice.browse_button.click()
    assert not window.action.isEnabled()
    window.close()
    works.pop()()
    assert models.models_root() == tmp_path / "data" / "models" and window.action.isEnabled()


def test_the_screen_reader_s_download_says_what_it_is_for_and_its_whole_size(make, monkeypatch, tmp_path):
    """docs/screen-lookup.md F4: 23 MB for two small models, said as one."""
    monkeypatch.setattr(models, "models_root", lambda: tmp_path)  # this PC may have them already
    window = make()
    window._planner = lambda asked, failing=(): plan_download(asked, failing=failing, free=plenty)
    window.open(spec=models.screen_models()[1])
    assert "Screen reading" in window.windowTitle() and "never leaves it" in window.why.text()
    assert window.size.text() == "23 MB" and window.server.requests == []
    assert window._in_place(downloaded=True) == "The model is in place: look up from the screen again."
