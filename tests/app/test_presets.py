"""The user's presets (issue #10, docs/presets.md F1-F3), on real files and the real controller."""

import copy
import json
import logging

import pytest

from realtime_subtitles.app import presets as core
from realtime_subtitles.app.preset_actions import PresetActions
from realtime_subtitles.app.presets import MOST, NAME_LENGTH, SETTINGS, Presets, name_problem, values_now
from realtime_subtitles.infra import settings as store
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from tests.app.test_changing_languages import choosing  # noqa: F401
from tests.app.test_controller import app, settle  # noqa: F401
from tests.app.test_reset import OWN_LOOK, WORDS, another, same_as_the_file

IDS = [".".join(name) for name in SETTINGS]


@pytest.fixture
def kept(choosing, tmp_path):  # noqa: F811
    """The controller and the presets on real files: a new user's settings, every speech model there."""
    path = choosing.path = tmp_path / "settings.json"
    choosing.disk.gone.clear()
    choosing._save_setting = lambda *setting: store.save_setting(*setting, path)
    choosing._forget = lambda gone: store.forget_choices(gone, path)
    choosing._save_many = lambda values: store.save_choices(values, path)
    choosing.file = tmp_path / "presets.json"
    choosing.presets = PresetActions(Presets(choosing.file), choosing)
    store.save_setting("save_folder", "path", choosing.settings["save_folder"]["path"], path)
    return choosing


def set_all(controller, names=SETTINGS):
    """Every setting a preset holds, changed by hand."""
    for section, key in names:
        controller.apply_setting(section, key, another((section, key)))


def now(controller):
    return values_now(controller.settings)


def test_a_preset_holds_the_fifteen_settings_and_never_the_translator_or_saving():
    assert len(SETTINGS) == 15 and {section for section, _ in SETTINGS} == {"languages", "sources", "lines", "window"}
    assert ("window", "locked") not in SETTINGS and ("window", "shown") not in SETTINGS
    assert all(known(another(name)) for name, known in SETTINGS.items())


def test_picking_brings_all_fifteen_back_and_touches_no_other_setting(kept, qapp):
    set_all(kept)
    saved = now(kept)
    kept.presets.save("French film")
    kept.reset()
    kept.apply_setting("translator", "provider", "claude")
    kept.apply_setting("transcript", "enabled", True)
    others = {section: {key: value for key, value in values.items() if (section, key) not in SETTINGS}
              for section, values in copy.deepcopy(kept.settings).items()}
    kept.presets.pick("French film")
    settle(kept, qapp)
    assert now(kept) == saved and same_as_the_file(kept) == []
    assert {section: {key: value for key, value in values.items() if (section, key) not in SETTINGS}
            for section, values in kept.settings.items()} == others
    assert kept.presets.state().now == {"French film"}


def test_a_preset_of_the_defaults_leaves_no_choice_in_the_settings_file(kept):
    kept.presets.save("Plain")
    set_all(kept)
    kept.presets.pick("Plain")
    assert not {"languages", "sources", "lines", "window"} & set(json.loads(kept.path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("name", SETTINGS, ids=IDS)
def test_the_mark_goes_with_any_one_setting_and_comes_back_with_it(kept, name):
    before = kept.settings[name[0]].get(name[1])
    kept.presets.save("Mine")
    assert kept.presets.state().now == {"Mine"}
    kept.apply_setting(*name, another(name))
    assert kept.presets.state().now == set()
    kept.apply_setting(*name, before)
    assert kept.presets.state().now == {"Mine"}


def test_the_theme_s_own_value_chosen_by_hand_is_the_same_look(kept):
    kept.presets.save("Mine")
    kept.apply_setting("window", "font_size", 22)
    assert kept.presets.state().now == {"Mine"}


def test_a_preset_on_the_theme_s_own_value_gives_that_back_not_a_number_that_is_alike(kept):
    """0.85 chosen by hand in Light glass is Dark glass's own background: kept, it would follow into every theme."""
    kept.presets.save("Dark")
    kept.apply_setting("window", "theme", "light_glass")
    kept.apply_setting("window", "background_opacity", 0.85)
    kept.presets.pick("Dark")
    assert kept.settings["window"]["background_opacity"] is None and kept.presets.state().now == {"Dark"}
    kept.apply_setting("window", "theme", "light_glass")
    assert kept.window.look.background_opacity == 0.92


def test_back_returns_to_what_was_in_no_preset_after_one_pick_and_after_several(kept):
    for name, language in (("French film", "fr"), ("Japanese songs", "ja")):
        kept.apply_setting("languages", PC_AUDIO, language)
        kept.presets.save(name)
    assert not kept.presets.state().back
    set_all(kept)
    mine = now(kept)
    kept.presets.pick("French film")
    assert kept.presets.state().back
    kept.presets.pick("Japanese songs")
    kept.presets.pick("French film")
    kept.presets.back()
    assert now(kept) == mine and same_as_the_file(kept) == [] and not kept.presets.state().back
    kept.presets.pick("Japanese songs")
    kept.apply_setting("window", "line_pairs", 6)  # new work since: that is what to go back to
    kept.presets.pick("French film")
    kept.presets.back()
    assert kept.settings["window"]["line_pairs"] == 6 and kept.settings["languages"][PC_AUDIO] == "ja"


def test_a_pick_that_still_waits_for_a_model_is_not_taken_for_the_user_s_own(kept):
    for name, language in (("French film", "fr"), ("Japanese songs", "ja")):
        kept.apply_setting("languages", PC_AUDIO, language)
        kept.presets.save(name)
    set_all(kept, [("languages", PC_AUDIO), ("window", "theme"), ("window", "line_pairs")])
    mine = now(kept)
    kept.disk.gone.update(spec.key for spec in models.recognizers())
    kept.presets.pick("French film")
    assert kept.asked and kept.settings["languages"][PC_AUDIO] == mine["languages", PC_AUDIO]  # it waits
    assert kept.settings["window"]["theme"] == "dark_glass" and kept.presets.state().now == set()
    kept.model_declined()
    kept.presets.pick("Japanese songs")
    kept.disk.gone.clear()
    kept.model_ready()
    assert kept.settings["languages"][PC_AUDIO] == "ja" and kept.presets.state().now == {"Japanese songs"}
    kept.presets.back()
    assert now(kept) == mine


def test_after_its_preset_is_deleted_a_look_is_the_user_s_own_again(kept):
    kept.presets.save("Other")
    set_all(kept)
    mine = now(kept)
    kept.presets.save("Mine")
    kept.presets.pick("Other")
    kept.presets.pick("Mine")
    kept.presets.delete("Mine")
    assert now(kept) == mine
    kept.presets.pick("Other")
    kept.presets.back()
    assert now(kept) == mine


def test_a_missing_model_waits_and_the_rest_applies(kept, qapp):
    set_all(kept)
    kept.presets.save("French film")
    kept.reset()
    kept.disk.gone.update(spec.key for spec in models.recognizers())
    kept.presets.pick("French film")
    left = {("languages", PC_AUDIO), ("languages", MICROPHONE)}
    assert set(core.changes(kept.settings, kept.presets._presets.find("French film").values)) == left
    assert same_as_the_file(kept) == []  # what waits is not in the file yet
    kept.disk.gone.clear()
    kept.model_ready()
    settle(kept, qapp)
    assert kept.presets.state().now == {"French film"} and same_as_the_file(kept) == []


def test_an_earlier_language_that_waits_gives_way_to_the_preset(kept):
    kept.presets.save("Plain")
    kept.disk.gone.update(spec.key for spec in models.recognizers() if "x-asr" not in spec.key)
    kept.apply_setting("languages", PC_AUDIO, "ja")
    kept.apply_setting("window", "line_pairs", 5)
    kept.settings["languages"][PC_AUDIO] = "automatic"
    kept.presets.pick("Plain")
    kept.disk.gone.clear()
    kept.model_ready()
    assert kept.settings["languages"][PC_AUDIO] == "automatic"


def test_a_running_session_gets_the_languages_then_the_sources_and_goes_on(kept, qapp):
    kept.apply_setting("sources", MICROPHONE, True)
    set_all(kept, [("languages", MICROPHONE), ("lines", "one_sentence_per_line")])
    kept.presets.save("Both")
    kept.apply_setting("languages", MICROPHONE, "en")
    kept.apply_setting("lines", "one_sentence_per_line", True)
    kept.apply_setting("sources", MICROPHONE, False)
    kept.start()
    settle(kept, qapp)
    del kept.sessions.log[:]
    kept.presets.pick("Both")
    settle(kept, qapp)
    assert kept.running and [entry[:-1] for entry in kept.sessions.log] == [
        ("set_language", MICROPHONE, "fr"), ("start_source", MICROPHONE), ("set_one_sentence", False)]


def test_picking_neither_starts_nor_stops_a_session(kept, qapp):
    kept.presets.save("Plain")
    set_all(kept)
    kept.presets.pick("Plain")
    settle(kept, qapp)
    assert not kept.running and kept.sessions.log == []


def refuse_writes(monkeypatch):
    monkeypatch.setattr("os.replace", lambda *paths: (_ for _ in ()).throw(PermissionError(13, "in use")))


def test_a_settings_file_that_cannot_be_written_changes_nothing(kept, monkeypatch):
    kept.presets.save("Plain")
    set_all(kept)
    mine, files = now(kept), (kept.path.read_bytes(), kept.file.read_bytes())
    refuse_writes(monkeypatch)
    kept.presets.pick("Plain")
    assert now(kept) == mine and (kept.path.read_bytes(), kept.file.read_bytes()) == files
    assert kept.messages == ["Settings could not be saved: in use"] and not kept.presets.state().back


def test_a_presets_file_that_cannot_be_written_changes_no_preset(kept, monkeypatch):
    kept.presets.save("Plain")
    before, held = kept.file.read_bytes(), kept.presets.state().presets
    refuse_writes(monkeypatch)
    for work in (lambda: kept.presets.save("Two"), lambda: kept.presets.rename("Plain", "New"),
                 lambda: kept.presets.delete("Plain"), lambda: kept.presets.update("Plain")):
        work()
    assert kept.file.read_bytes() == before and kept.presets.state().presets == held
    assert kept.messages == ["Presets could not be saved: in use"] * 4


def test_presets_are_there_after_a_restart_in_the_order_saved(kept):
    for name in ("B", "A", "电影"):
        kept.presets.save(name)
    kept.presets.rename("A", "a")
    set_all(kept)
    kept.presets.update("B")
    kept.presets.delete("电影")
    again = Presets(kept.file)
    assert [preset.name for preset in again.all] == ["B", "a"] and again.all == kept.presets.state().presets
    assert again.all[0].values == now(kept) != again.all[1].values


def test_a_full_reset_leaves_the_presets_file_as_it_is(kept):
    set_all(kept)
    kept.presets.save("French film")
    before = kept.file.read_bytes()
    kept.reset()
    assert kept.file.read_bytes() == before and kept.presets.state().presets


def written(kept, content):
    kept.file.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return Presets(kept.file)


@pytest.mark.parametrize("content", ["not json", "[]", '{"presets": 5}', '{"version": 1}'])
def test_a_damaged_file_gives_no_presets_and_is_kept_aside_before_the_next_save(kept, content):
    read = written(kept, content)
    assert read.all == ()
    read.save("New", kept.settings)
    read.save("Newer", kept.settings)
    assert (kept.file.with_name("presets.unread.json")).read_text(encoding="utf-8") == content
    assert len(list(kept.file.parent.glob("presets.unread*"))) == 1 and len(Presets(kept.file).all) == 2
    written(kept, content).save("New", kept.settings)
    assert len(list(kept.file.parent.glob("presets.unread*"))) == 2  # never over an earlier one


def test_what_a_preset_may_not_hold_or_does_not_know_is_skipped(kept):
    """A translator or a saving switch written in by hand never takes effect (B2, B1)."""
    read = written(kept, {"presets": [
        {"name": "By hand", "settings": {
            "translator": {"provider": "claude"}, "transcript": {"enabled": True}, "audio_file": {"enabled": True},
            "lookups": {"save": True}, "languages": {"pc_audio": "klingon", "second": "ja", "microphone": ["fr"]},
            "window": {"theme": "neon", "font_size": 900, "line_pairs": True, "background_opacity": "half",
                       "original_color": "red", "locked": True}, "sources": {"pc_audio": 1}, "lines": 3}},
        {"name": "", "settings": {}}, "text", {"name": "Empty", "settings": {}}, {"name": "BY HAND", "settings": {
            "languages": {"second": "fr"}}}]})
    assert [(preset.name, preset.values) for preset in read.all] == [("By hand", {("languages", "second"): "ja"})]
    kept.presets._presets = read
    before = copy.deepcopy(kept.settings)
    kept.presets.pick("By hand")
    before["languages"]["second"] = "ja"
    assert kept.settings == before


def test_names(kept):
    names = [f"Preset {number}" for number in range(MOST - 1)]
    assert name_problem("Film", names) == "" and name_problem("x" * NAME_LENGTH, names) == ""
    for wrong in ("", "   ", "x" * (NAME_LENGTH + 1)):
        assert "1 to 30" in name_problem(wrong, names)
    assert "already" in name_problem(" pReset 3 ", names)
    assert "20 presets at most" in name_problem("Film", [*names, "One more"])
    assert name_problem("PRESET 3", [*names, "One more"], renamed="Preset 3") == ""  # its own name, in capitals
    assert "already" in name_problem("Preset 4", names, renamed="Preset 3")


def test_the_log_says_a_preset_was_applied_and_never_its_name(kept, caplog):
    with caplog.at_level(logging.INFO, logger="realtime_subtitles"):
        kept.presets.save("Secret film")
        kept.presets.rename("Secret film", "Secret song")
        set_all(kept)
        kept.presets.pick("Secret song")
        kept.presets.back()
        kept.presets.delete("Secret song")
    said = " ".join(record.getMessage() for record in caplog.records)
    assert "Secret" not in said and "preset_applied" in said


def test_the_lists_follow_a_change_once_however_many_settings_it_has(kept, qapp):
    kept.presets.save("Plain")
    set_all(kept)
    qapp.processEvents()
    told = []
    kept.presets.shown.connect(told.append)
    kept.presets.pick("Plain")
    qapp.processEvents()
    assert 1 <= len(told) <= 2 and told[-1].now == {"Plain"} and told[-1].back


def test_every_own_look_and_word_of_the_reset_tests_is_a_real_value():
    assert all(known({**OWN_LOOK, **WORDS}[name]) for name, known in SETTINGS.items() if name in {**OWN_LOOK, **WORDS})
