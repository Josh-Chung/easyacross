"""The settings window's Saving page: TF1-TF4, AF1-AF2 and SF1-SF2 in words and switches."""

import copy

import pytest

from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.output.save_folder import resolve
from realtime_subtitles.ui.settings_saving import SavingPage

NEXT_SESSION = "applies from the next session"

DEFAULT_FOLDER = load_defaults()["save_folder"]["path"]


@pytest.fixture
def page(qapp, monkeypatch):
    for name in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        monkeypatch.delenv(name, raising=False)
    picked = []
    page = SavingPage(copy.deepcopy(load_defaults()), pick_folder=lambda current: picked.pop(0) if picked else None)
    changes = []
    page.changed.connect(lambda *change: changes.append(change))
    page.picked, page.changes = picked, changes
    yield page
    page.close()


def test_the_page_opens_on_the_saved_values(page):
    assert not page.transcript_box.isChecked() and page.plain_text_box.isChecked() and not page.srt_box.isChecked()
    assert not page.audio_box.isChecked() and not page.lookups_box.isChecked()
    assert page.folder_path.toolTip() == str(resolve(DEFAULT_FOLDER))


def test_each_switch_says_what_changed(page):
    page.transcript_box.setChecked(True)
    page.srt_box.setChecked(True)
    page.plain_text_box.setChecked(False)
    page.audio_box.setChecked(True)
    page.lookups_box.setChecked(True)
    assert page.changes == [("transcript", "enabled", True), ("transcript", "srt", True),
                            ("transcript", "plain_text", False), ("audio_file", "enabled", True),
                            ("lookups", "save", True)]


def test_the_formats_wait_until_transcript_saving_is_on(page):
    assert not page.plain_text_box.isEnabled() and not page.srt_box.isEnabled()
    page.transcript_box.setChecked(True)
    assert page.plain_text_box.isEnabled() and page.srt_box.isEnabled()


def test_the_notes_the_rules_ask_for_are_beside_their_switches(page):
    assert "audio file" in page.srt_note.text() and "shift" in page.srt_note.text()  # TF4
    assert "consent" in page.consent_note.text()  # AF1
    assert "headphones" in page.headphones_note.text()  # AF2


def test_browse_picks_the_folder_and_a_cancel_changes_nothing(page, tmp_path):
    page.browse_button.click()
    assert page.changes == []
    page.picked.append(str(tmp_path))
    page.browse_button.click()
    assert page.changes == [("save_folder", "path", str(tmp_path))] and page.folder_path.toolTip() == str(tmp_path)
    page.default_button.click()
    assert page.changes[-1] == ("save_folder", "path", DEFAULT_FOLDER)


def test_a_folder_inside_onedrive_draws_the_warning(page, tmp_path, monkeypatch):
    monkeypatch.setenv("OneDrive", str(tmp_path / "OneDrive"))
    page.picked.append(str(tmp_path / "OneDrive" / "Subtitles"))
    page.browse_button.click()
    assert not page.onedrive_warning.isHidden() and "OneDrive" in page.onedrive_warning.text()
    assert "lookups" in page.onedrive_warning.text()  # #7 F6: they are saved there too
    page.picked.append(str(tmp_path / "Local"))
    page.browse_button.click()
    assert page.onedrive_warning.isHidden()


def test_a_switch_turned_on_mid_session_says_it_waits_for_the_next_session(page):
    page.set_running(True)
    assert page.audio_note.isHidden() and page.transcript_note.isHidden()
    page.audio_box.setChecked(True)
    assert not page.audio_note.isHidden() and page.audio_note.words.startswith("Note: ") and NEXT_SESSION in page.audio_note.words
    assert page.transcript_note.isHidden()
    page.audio_box.setChecked(False)  # off takes effect at once (SE2)
    assert page.audio_note.isHidden()
    page.audio_box.setChecked(True)
    page.set_running(False)
    assert page.audio_note.isHidden()  # the next session has it from the start


def test_a_switch_that_was_on_at_start_says_nothing_when_turned_off_and_on_again_later(page):
    page.transcript_box.setChecked(True)
    page.set_running(True)
    page.transcript_box.setChecked(False)
    assert page.transcript_note.isHidden()
    page.transcript_box.setChecked(True)  # its file was closed: the next one opens at the next Start
    assert page.transcript_note.words.startswith("Note: ") and not page.transcript_note.isHidden()


def test_a_folder_changed_mid_session_waits_for_the_next_session(page, tmp_path):
    page.set_running(True)
    page.picked.append(str(tmp_path))
    page.browse_button.click()
    assert not page.folder_note.isHidden() and page.folder_note.words.startswith("Note: ") and NEXT_SESSION in page.folder_note.words


def test_a_switch_flipped_in_the_tray_shows_here_without_being_sent_back(page):
    page.set_running(True)
    page.reflect("audio_file", "enabled", True)
    assert page.audio_box.isChecked() and not page.audio_note.isHidden() and page.changes == []


def test_a_long_folder_path_is_shortened_in_the_middle_and_whole_in_its_tooltip(page):
    deep = "D:\\" + "\\".join(["a rather long folder name"] * 8) + "\\Subtitles"
    page.reflect("save_folder", "path", deep)
    shown = page.folder_path.text()
    assert page.folder_path.toolTip() == deep and shown != deep and "…" in shown
    assert shown.startswith("D:\\") and shown.endswith("Subtitles")


def test_save_lookups_applies_from_the_next_lookup_so_a_session_never_makes_it_wait(page):
    assert "hidden" in page.lookups_note.text() and "next lookup" in page.lookups_note.text()
    page.set_running(True)
    page.lookups_box.setChecked(True)
    assert all(note.isHidden() for note in (page.transcript_note, page.audio_note, page.folder_note))
    page.reflect("lookups", "save", False)  # switched in the tray
    assert not page.lookups_box.isChecked() and page.changes == [("lookups", "save", True)]


def test_each_audio_quality_says_its_numbers_and_an_hour_s_size(page):
    from realtime_subtitles.output.audio_file import QUALITIES

    shown = {page.quality_box.itemData(index): page.quality_box.itemText(index) for index in range(page.quality_box.count())}
    assert list(shown) == list(QUALITIES) and page.quality_box.currentData() == "speech"
    for name, quality in QUALITIES.items():
        assert f"({quality.kbps} kbps, {'mono' if quality.channels == 1 else 'stereo'})" in shown[name]
        said = int(shown[name].split("about ")[1].split(" MB")[0])
        assert abs(said - quality.kbps * 0.45) < 1


def test_the_audio_quality_waits_until_audio_saving_is_on_and_says_what_changed(page):
    assert not page.quality_box.isEnabled()
    page.audio_box.setChecked(True)
    page.quality_box.setCurrentIndex(2)
    assert page.quality_box.isEnabled() and page.changes[-1] == ("audio_file", "quality", "music")
    page.reflect("audio_file", "quality", "a name from a newer version")
    assert page.quality_box.currentData() == "speech" and page.changes[-1] == ("audio_file", "quality", "music")


def test_a_quality_changed_while_a_file_is_written_says_it_waits_for_the_next_session(page):
    page.audio_box.setChecked(True)
    page.quality_box.setCurrentIndex(1)
    assert page.quality_note.isHidden()
    page.set_running(True)
    page.quality_box.setCurrentIndex(2)
    assert page.quality_note.words.startswith("Note: This applies from the next session") and not page.quality_note.isHidden()
    assert page.quality_note.font().pixelSize() > page.quality_help.font().pixelSize() or (
        page.quality_note.font().pointSizeF() > page.quality_help.font().pointSizeF())  # not one more line of help
    page.quality_box.setCurrentIndex(1)  # back to what the file has
    assert page.quality_note.isHidden()
    page.quality_box.setCurrentIndex(2)
    page.audio_box.setChecked(False)  # the file is closed
    assert page.quality_note.isHidden()
