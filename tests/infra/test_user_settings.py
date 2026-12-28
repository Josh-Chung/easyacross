"""Each user's own settings, layered over the Settings Contract's defaults (DI2, SF1, PHASE 1 contract)."""

import json

import pytest

from realtime_subtitles.infra.settings import VERSION, forget_choices, load_defaults, load_settings, save_setting


def test_without_a_settings_file_every_value_is_its_default(tmp_path):
    assert load_settings(tmp_path / "settings.json") == load_defaults()


def test_a_saved_value_comes_back_and_every_other_value_keeps_its_default(tmp_path):
    path = tmp_path / "RealtimeSubtitles" / "settings.json"  # the folder is made on the first save
    save_setting("window", "theme", "outline_only", path)
    save_setting("transcript", "srt", True, path)
    settings = load_settings(path)
    assert settings["window"]["theme"] == "outline_only" and settings["transcript"]["srt"] is True
    assert settings["window"]["line_pairs"] == load_defaults()["window"]["line_pairs"]
    assert settings["transcript"]["enabled"] is False


def test_the_file_holds_only_what_the_user_changed(tmp_path):
    path = tmp_path / "settings.json"
    save_setting("window", "font_size", 28, path)
    assert json.loads(path.read_text(encoding="utf-8")) == {"window": {"font_size": 28}, "settings_file": {"version": VERSION}}


def test_a_file_from_before_issue_2_keeps_chinese_and_english_and_a_new_user_follows_windows(tmp_path):
    """An update changes nothing for people who already use the app (PRD F2)."""
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": {"locked": True}}), encoding="utf-8")
    before = {"translate_into": "zh-Hans", "second": "en", "pc_audio": "en_zh", "microphone": "en_zh"}
    assert load_settings(path)["languages"] == before and load_settings(path)["window"]["locked"] is True
    save_setting("languages", "second", "ja", path)  # their first change keeps the rest as it was
    assert load_settings(path)["languages"] == {**before, "second": "ja"}
    new = tmp_path / "new.json"
    save_setting("window", "locked", True, new)  # a new user's first change says nothing about languages
    assert load_settings(new)["languages"] == load_defaults()["languages"]


OLD_SAVE_FOLDER = r"{Documents}\Realtime Subtitles"


@pytest.mark.parametrize("stamp", [{}, {"settings_file": {"version": 2}}])
def test_whoever_had_the_app_before_its_new_name_goes_on_saving_where_they_did(tmp_path, stamp):
    """Versions 0.1.0 (no version in the file) and 0.2.0 (version 2), with no folder chosen (rename PRD F2)."""
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": {"locked": True}, **stamp}), encoding="utf-8")
    assert load_settings(path)["save_folder"]["path"] == OLD_SAVE_FOLDER
    save_setting("window", "locked", False, path)  # their next change writes it down
    assert json.loads(path.read_text(encoding="utf-8"))["save_folder"] == {"path": OLD_SAVE_FOLDER}
    assert load_settings(path)["save_folder"]["path"] == OLD_SAVE_FOLDER


def test_a_save_folder_chosen_before_the_new_name_stays(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"save_folder": {"path": r"E:\字幕"}, "settings_file": {"version": 2}}), encoding="utf-8")
    assert load_settings(path)["save_folder"]["path"] == r"E:\字幕"


def test_a_new_user_saves_in_the_folder_with_the_new_name_also_after_their_first_change(tmp_path):
    path = tmp_path / "settings.json"
    save_setting("window", "locked", True, path)
    assert load_settings(path)["save_folder"] == load_defaults()["save_folder"]


def test_after_a_reset_an_earlier_user_saves_where_a_new_one_does(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": {"locked": True}, "settings_file": {"version": 2}}), encoding="utf-8")
    forget_choices(lambda section, key: True, path)
    assert load_settings(path)["save_folder"] == load_defaults()["save_folder"]


def test_a_file_of_version_2_keeps_its_own_languages(tmp_path):
    """Only a file from before issue #2 means Chinese and English."""
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": {"locked": True}, "settings_file": {"version": 2}}), encoding="utf-8")
    assert load_settings(path)["languages"] == load_defaults()["languages"]


@pytest.mark.parametrize("version", ["2", None, [2]])
def test_a_version_that_is_not_a_number_does_not_stop_the_app(tmp_path, version):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": {"locked": True}, "settings_file": {"version": version}}), encoding="utf-8")
    assert load_settings(path)["window"]["locked"] is True


def test_a_section_the_defaults_do_not_have_is_kept(tmp_path):
    path = tmp_path / "settings.json"
    save_setting("window_positions", "1920x1080@0,0*1.25", [100, 800, 1200, 180], path)
    assert load_settings(path)["window_positions"] == {"1920x1080@0,0*1.25": [100, 800, 1200, 180]}


def test_saving_writes_utf8_without_bom_and_leaves_no_temporary_file(tmp_path):
    path = tmp_path / "settings.json"
    save_setting("save_folder", "path", r"E:\字幕", path)
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf") and path.read_text(encoding="utf-8").count("字幕") == 1
    assert [item.name for item in tmp_path.iterdir()] == ["settings.json"]


def test_a_damaged_settings_file_falls_back_to_the_defaults_without_a_crash(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{ not json", encoding="utf-8")
    assert load_settings(path) == load_defaults()
    save_setting("window", "locked", True, path)  # the next change writes a sound file again
    assert load_settings(path)["window"]["locked"] is True


def test_a_value_of_the_wrong_shape_in_the_file_is_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": "not a table", "transcript": {"enabled": True}}), encoding="utf-8")
    settings = load_settings(path)
    assert settings["window"] == load_defaults()["window"] and settings["transcript"]["enabled"] is True


def test_the_default_place_is_the_users_own_settings_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    save_setting("window", "locked", True)
    assert (tmp_path / "RealtimeSubtitles" / "settings.json").is_file()
    assert load_settings()["window"]["locked"] is True


def test_forgetting_choices_brings_their_defaults_back_and_keeps_the_others(tmp_path):
    path = tmp_path / "settings.json"
    for choice in (("window", "theme", "outline_only"), ("window", "font_size", 28), ("transcript", "srt", True)):
        save_setting(*choice, path)
    forget_choices(lambda section, key: (section, key) != ("window", "font_size"), path)
    assert json.loads(path.read_text(encoding="utf-8")) == {"window": {"font_size": 28}, "settings_file": {"version": VERSION}}


def test_forgetting_everything_in_a_file_from_before_issue_2_gives_a_new_users_languages(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": {"locked": True}}), encoding="utf-8")
    forget_choices(lambda section, key: True, path)
    assert load_settings(path)["languages"] == load_defaults()["languages"]


def test_a_forgetting_that_cannot_be_written_leaves_the_file_as_it_was(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    save_setting("window", "font_size", 28, path)
    before = path.read_bytes()
    monkeypatch.setattr("os.replace", lambda *paths: (_ for _ in ()).throw(PermissionError("in use")))
    with pytest.raises(PermissionError):
        forget_choices(lambda section, key: True, path)
    assert path.read_bytes() == before
