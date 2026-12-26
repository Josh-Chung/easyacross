"""A reset to the defaults (issue #9, docs/reset-settings.md F1, F2, F5), on a real settings file."""

import json

import pytest

from realtime_subtitles.app import reset
from realtime_subtitles.infra import settings as store
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui import theme
from tests.app.test_changing_languages import choosing  # noqa: F401
from tests.app.test_controller import app, settle  # noqa: F401

OWN_LOOK = {("window", "font_family"): "Arial", ("window", "font_size"): 28, ("window", "background_opacity"): 0.5,
            ("window", "original_color"): "#ff0000", ("window", "translation_color"): "#00ff00"}
WORDS = {("languages", "translate_into"): "fr", ("languages", "second"): "ja", ("languages", PC_AUDIO): "ko",
         ("languages", MICROPHONE): "fr", ("window", "theme"): "outline_only", ("lookups", "copy_to_read"): "yes",
         ("translator", "models"): {"openai": "own"}, ("translator", "prices"): {"own": [1.0, 2.0]},
         ("speech_models", "two_at_once"): "lighter", ("interface", "language"): "zh_Hans"}


def another(name):
    """A value that is not the setting's default."""
    section, key = name
    default = store.load_defaults().get(section, {}).get(key)
    if name in OWN_LOOK or name in WORDS:
        return {**OWN_LOOK, **WORDS}[name]
    if isinstance(default, bool):
        return not default
    return default + 1 if isinstance(default, (int, float)) else f"{default} other"


@pytest.fixture
def kept(choosing, tmp_path):  # noqa: F811
    """The controller on a settings file with every setting changed; every speech model is there."""
    path = tmp_path / "settings.json"
    for section, key in reset.every_setting():
        store.save_setting(section, key, another((section, key)), path)
    store.save_setting("speech_models", "folder", "E:/models", path)
    choosing.disk.gone.clear()
    choosing.settings.clear()
    choosing.settings.update(store.load_settings(path))
    choosing.path = path
    choosing._save_setting = lambda *setting: store.save_setting(*setting, path)
    choosing._forget = lambda gone: store.forget_choices(gone, path)
    return choosing


def same_as_the_file(controller):
    loaded = store.load_settings(controller.path)
    return [name for name in reset.every_setting()
            if controller.settings[name[0]].get(name[1]) != loaded[name[0]].get(name[1])]


def test_every_setting_counts_as_changed_and_then_none(kept):
    assert set(reset.changes(kept.settings)) == set(reset.every_setting())
    assert reset.changes(store.load_defaults()) == {}


def test_a_full_reset_gives_a_new_users_settings_apart_from_the_models_folder(kept, qapp):
    assert kept.reset()
    settle(kept, qapp)
    expected = store.load_defaults()
    expected["speech_models"]["folder"] = "E:/models"
    loaded = store.load_settings(kept.path)
    assert loaded.pop("settings_file") == {"version": store.VERSION} and loaded == expected
    assert reset.changes(kept.settings) == {} and same_as_the_file(kept) == []


@pytest.mark.parametrize("name", reset.every_setting(), ids=".".join)
def test_one_settings_reset_changes_nothing_else(kept, qapp, name):
    before = json.loads(kept.path.read_text(encoding="utf-8"))
    assert kept.reset([name])
    settle(kept, qapp)
    del before[name[0]][name[1]]
    after = json.loads(kept.path.read_text(encoding="utf-8"))
    assert after == {section: values for section, values in before.items() if values}
    assert same_as_the_file(kept) == []


def test_a_file_that_cannot_be_written_changes_nothing_and_says_so(kept, qapp, monkeypatch):
    before, held = kept.path.read_bytes(), json.dumps(kept.settings)
    monkeypatch.setattr("os.replace", lambda *paths: (_ for _ in ()).throw(PermissionError(13, "in use")))
    assert not kept.reset()
    settle(kept, qapp)
    assert kept.path.read_bytes() == before and json.dumps(kept.settings) == held
    assert kept.messages == ["Settings could not be saved: in use"] and kept.changes == []


def test_swapped_hotkeys_all_come_back(kept):
    """Windows refuses a combination that another hotkey of the app still holds."""
    defaults = store.load_defaults()["hotkeys"]
    kept.settings["hotkeys"].update(start_stop_session=defaults["lookup"], lookup=defaults["start_stop_session"])
    taken, problems = kept.hotkeys.registered, []
    register = kept.hotkeys.register
    kept.hotkeys.register = lambda name, text: "taken" if text in [held for other, held in taken.items() if other != name] \
        else register(name, text)
    kept.hotkeys.unregister_all = taken.clear
    taken.update(kept.settings["hotkeys"])
    kept.hotkey_problem.connect(lambda name, problem: problems.append(problem))
    kept.reset()
    assert taken == defaults and not any(problems)


def test_in_a_session_what_can_apply_does_and_the_rest_is_named(kept, qapp):
    kept.settings["sources"][PC_AUDIO] = True
    kept.start()
    settle(kept, qapp)
    del kept.sessions.log[:], kept.messages[:]
    kept.reset(labels={("recognition", "threads"): "Threads", ("window", "theme"): "Theme",
                       ("cleanup", "repeats_and_fillers"): "Cleanup"})
    settle(kept, qapp)
    asked = [entry[:-1] for entry in kept.sessions.log]
    assert ("set_language", MICROPHONE, "automatic") in asked and ("start_source", MICROPHONE) in asked
    assert asked.index(("set_language", MICROPHONE, "automatic")) < asked.index(("start_source", MICROPHONE))
    assert ("saving_off", "transcript") in asked and ("saving_off", "audio") in asked and kept.running
    assert [text for text in kept.messages if "next session" in text] == ["From the next session: Cleanup, Threads."]


def test_a_language_whose_model_is_missing_waits_and_everything_else_is_reset(kept, qapp):
    kept.disk.gone.update(spec.key for spec in models.recognizers())
    kept.reset()
    settle(kept, qapp)
    assert len(kept.asked) == 1 and kept.settings["languages"][PC_AUDIO] == "ko"
    assert store.load_settings(kept.path)["languages"] == {**store.load_defaults()["languages"], PC_AUDIO: "ko", MICROPHONE: "fr"}
    assert set(reset.changes(kept.settings)) == {("languages", PC_AUDIO), ("languages", MICROPHONE)}
    kept.disk.gone.clear()
    kept.model_ready()
    settle(kept, qapp)
    assert reset.changes(kept.settings) == {}
    assert "languages" not in json.loads(kept.path.read_text(encoding="utf-8"))  # defaults, not choices


def test_not_now_keeps_the_language_and_another_choice_is_saved(kept, qapp):
    kept.disk.gone.update(spec.key for spec in models.recognizers())
    kept.reset()
    kept.model_declined()
    assert kept.settings["languages"][PC_AUDIO] == "ko" == store.load_settings(kept.path)["languages"][PC_AUDIO]
    kept.reset()
    kept.disk.gone.clear()
    kept.apply_setting("languages", PC_AUDIO, "ja")  # chosen while the reset one waits
    settle(kept, qapp)
    assert store.load_settings(kept.path)["languages"][PC_AUDIO] == "ja"


def test_the_window_goes_back_to_its_place_which_is_not_kept_as_a_choice(kept, qapp):
    kept.window.setGeometry(40, 40, 700, 300)
    kept.window._report_placement()
    assert kept.settings[reset.PLACES] and reset.PLACES in json.loads(kept.path.read_text(encoding="utf-8"))
    kept.reset()
    kept.window._report_placement()
    rect = kept.window.geometry()
    assert [rect.x(), rect.y(), rect.width(), rect.height()] == kept.window.default_place()
    assert not kept.settings[reset.PLACES] and reset.PLACES not in json.loads(kept.path.read_text(encoding="utf-8"))
    assert kept.window.isVisible() and not kept.settings["window"]["locked"]


def test_the_plain_look_is_the_default_themes():
    """A slider moved and put back is no change: the theme's own value counts as the default."""
    settings, plain = store.load_defaults(), theme.load_look(store.load_defaults()["window"]["theme"], {})
    settings["window"]["font_size"] = plain.size_original
    assert reset.changes(settings) == {}
