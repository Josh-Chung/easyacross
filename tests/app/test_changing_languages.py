"""A language chosen while the app runs: at once in a session, or once its speech model is there (issue #2, PRD F6)."""

import copy
import queue

import pytest

from realtime_subtitles.app import controller, live
from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.pipeline.stream_worker import FALLING_BEHIND, StreamNotice, stream_message
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.direction import Targets
from tests.app.test_controller import app, settle, shown_sources, tray_label  # noqa: F401
from tests.app.test_live import EchoProvider, Idle


class Disk:
    """missing_model: the models that are not on this PC, by what a source speaks."""

    def __init__(self, folder):
        self.folder, self.gone = folder, set()

    def __call__(self, spoken, lighter=False):
        spec, _ = models.for_spoken(spoken, lighter)
        return ModelNotReady(spec, self.folder, ["tokens.txt: missing"]) if spec.key in self.gone else None


@pytest.fixture
def choosing(app, tmp_path):  # noqa: F811
    """The controller, with only the default model downloaded: none for other languages yet."""
    disk = app.disk = app.missing_model = Disk(tmp_path)
    disk.gone.update(spec.key for spec in models.recognizers() if spec.key != models.for_spoken(EN_ZH)[0].key)
    app.asked, app.changes = [], []
    app.model_needed.connect(app.asked.append)
    app.setting_changed.connect(lambda *change: app.changes.append(change))
    return app


def test_a_language_whose_model_is_there_changes_at_once_in_a_running_session(choosing, qapp):
    choosing.disk.gone.clear()
    choosing.start()
    choosing.apply_setting("languages", PC_AUDIO, "ja")
    choosing.apply_setting("languages", "translate_into", "fr")
    settle(choosing, qapp)
    assert choosing.sessions.log == [("start", 1), ("set_language", PC_AUDIO, "ja", 1),
                                     ("set_language", "translate_into", "fr", 1)]
    assert choosing.saved[-2:] == [("languages", PC_AUDIO, "ja"), ("languages", "translate_into", "fr")]


def test_while_stopped_a_language_is_only_remembered_for_the_next_start(choosing, qapp):
    choosing.apply_setting("languages", MICROPHONE, EN_ZH)
    settle(choosing, qapp)
    assert choosing.sessions.log == [] and choosing.settings["languages"][MICROPHONE] == EN_ZH


def test_a_language_whose_model_is_not_here_waits_for_the_download_then_changes_by_itself(choosing, qapp):
    choosing.start()
    before = choosing.settings["languages"][PC_AUDIO]
    choosing.apply_setting("languages", PC_AUDIO, "ja")
    settle(choosing, qapp)
    assert [needed.spec.key for needed in choosing.asked] == [models.for_spoken("ja")[0].key]
    assert choosing.settings["languages"][PC_AUDIO] == before and choosing.sessions.log == [("start", 1)]
    assert not [saved for saved in choosing.saved if saved[0] == "languages"]
    choosing.disk.gone.clear()
    choosing.model_ready()
    settle(choosing, qapp)
    assert choosing.sessions.log[-1] == ("set_language", PC_AUDIO, "ja", 1)
    assert choosing.settings["languages"][PC_AUDIO] == "ja"


def test_not_now_puts_the_earlier_choice_back(choosing, qapp):
    before = choosing.settings["languages"][PC_AUDIO]
    choosing.apply_setting("languages", PC_AUDIO, "ko")
    choosing.changes.clear()
    choosing.model_declined()
    assert choosing.changes == [("languages", PC_AUDIO, before)]  # an open settings window shows it again
    choosing.disk.gone.clear()
    choosing.model_ready()  # a later download of the same model, from a Start: the old choice is not taken up
    assert choosing.settings["languages"][PC_AUDIO] == before


def test_a_later_choice_takes_the_place_of_the_one_that_waits(choosing, qapp):
    choosing.apply_setting("languages", PC_AUDIO, "ko")
    choosing.apply_setting("languages", PC_AUDIO, EN_ZH)  # its model is here
    choosing.disk.gone.clear()
    choosing.model_ready()
    assert choosing.settings["languages"][PC_AUDIO] == EN_ZH


def test_both_sources_may_wait_for_the_one_download(choosing, qapp):
    choosing.apply_setting("languages", PC_AUDIO, "ko")
    choosing.apply_setting("languages", MICROPHONE, DETECT)
    choosing.disk.gone.clear()
    choosing.model_ready()
    assert (choosing.settings["languages"][PC_AUDIO], choosing.settings["languages"][MICROPHONE]) == ("ko", DETECT)


def test_a_source_switched_on_mid_session_waits_for_its_model_too(choosing, qapp):
    choosing.settings["languages"][MICROPHONE] = "fr"
    choosing.settings["sources"][MICROPHONE] = False
    choosing.start()
    choosing.set_source(MICROPHONE, True)
    settle(choosing, qapp)
    assert len(choosing.asked) == 1 and choosing.sessions.log == [("start", 1)]
    assert all(shown[MICROPHONE] is False for shown in shown_sources(choosing))  # the switch went back
    choosing.disk.gone.clear()
    choosing.model_ready()
    settle(choosing, qapp)
    assert choosing.sessions.log[-1] == ("start_source", MICROPHONE, 1)


def test_the_models_the_sources_need_are_asked_for_one_at_a_time(choosing):
    choosing.settings["languages"].update({PC_AUDIO: EN_ZH, MICROPHONE: "fr"})
    choosing.disk.gone.add(models.for_spoken(EN_ZH)[0].key)
    choosing.ask_for_models()
    assert [needed.spec.key for needed in choosing.asked] == [models.for_spoken(EN_ZH)[0].key]
    choosing.disk.gone.discard(models.for_spoken(EN_ZH)[0].key)
    choosing.model_ready()  # the first is in place: now the second
    assert choosing.asked[-1].spec.key == models.for_spoken("fr")[0].key and len(choosing.asked) == 2
    choosing.disk.gone.clear()
    choosing.model_ready()
    assert len(choosing.asked) == 2


def test_a_source_that_is_off_needs_no_model(choosing):
    choosing.settings["languages"][MICROPHONE] = "fr"
    choosing.settings["sources"][MICROPHONE] = False
    choosing.ask_for_models()
    assert choosing.asked == []


# The live session


class Listening:
    """Stands in for the session: which engines it was given."""

    def __init__(self, plans, ui, open_sinks, translate=None, **options):
        self.sources, self.changed = [plan.source for plan in plans], []
        self.engines = [plan.make_engine() for plan in plans]

    def change_engine(self, source, engine):
        self.changed.append((source, engine))


@pytest.fixture
def session(monkeypatch):
    for name, stand_in in (("Session", Listening), ("AudioHost", Idle), ("DeviceMonitor", Idle)):
        monkeypatch.setattr(live, name, stand_in)
    settings = copy.deepcopy(load_defaults())
    settings["languages"].update(translate_into="en", second="off", pc_audio="ja", microphone=EN_ZH)
    return live.LiveSession(settings, lambda source, spoken, lighter=False: (source, spoken), queue.Queue(), provider=EchoProvider())


def test_a_session_gives_each_source_an_engine_for_what_it_speaks(session):
    assert session._session.engines == [(PC_AUDIO, "ja"), (MICROPHONE, EN_ZH)]


def test_a_source_s_new_language_reaches_only_its_own_engine(session):
    session.set_language(PC_AUDIO, "ko")
    session.set_language(PC_AUDIO, "ko")  # chosen again: nothing changes
    session.set_language(MICROPHONE, "automatic")  # English and Chinese on a Chinese Windows, as it was
    assert session._session.changed == [(PC_AUDIO, (PC_AUDIO, "ko"))]


def test_a_source_that_is_off_takes_its_new_language_when_it_is_switched_on(session, monkeypatch):
    session._session.sources.remove(MICROPHONE)
    session.set_language(MICROPHONE, "fr")
    assert session._session.changed == []
    started = []
    session._session.start_source = lambda plan: started.append(plan.make_engine())
    session.start_source(MICROPHONE)
    assert started == [(MICROPHONE, "fr")]


def test_the_language_lines_go_into_changes_from_the_next_line_on(session, monkeypatch):
    given = []
    monkeypatch.setattr(session._translator, "set_targets", given.append)
    session.set_language("translate_into", "fr")
    session.set_language("second", "en")
    assert given == [Targets("fr"), Targets("fr", "en")]


# --- the subtitle window's and the tray's language controls (PRD F7 and F16) ---------------------

def heavy_session(app, choice="accurate"):  # noqa: F811
    """Both sources on, French beside Japanese: two large models, all of them on this PC."""
    app.disk.gone.clear()
    app.settings["sources"] = {PC_AUDIO: True, MICROPHONE: True}
    app.settings["languages"].update({PC_AUDIO: "fr", MICROPHONE: "ja", "translate_into": "zh-Hans"})
    app.settings["speech_models"]["two_at_once"] = choice
    app.start()


def test_a_choice_in_the_window_s_menu_is_made_and_shown(choosing, qapp):
    choosing.disk.gone.clear()
    choosing.window.controls.menu.chosen.emit("translate_into", "de")
    choosing.window.controls.menu.chosen.emit(PC_AUDIO, "ko")
    assert choosing.settings["languages"]["translate_into"] == "de" and choosing.settings["languages"][PC_AUDIO] == "ko"
    assert choosing.window.controls.language_button.text().startswith("→ German")
    assert choosing.window.controls.menu.lists[PC_AUDIO].title() == "PC audio: Korean"


def test_lighter_shows_on_the_window_only_while_a_heavy_mix_runs(choosing, qapp):
    button, item = choosing.window.controls.lighter_button, choosing.tray._lighter
    heavy_session(choosing)
    assert not button.isHidden() and not button.isChecked() and item.isVisible()
    choosing.apply_setting("languages", MICROPHONE, EN_ZH)  # an ordinary mix
    assert button.isHidden() and not item.isVisible()
    choosing.apply_setting("languages", MICROPHONE, "ja")
    choosing.stop()
    assert button.isHidden() and item.isVisible()  # stopped, the tray still sets the next session's way
    settle(choosing, qapp)


def test_a_click_on_lighter_switches_the_running_session_both_ways(choosing, qapp):
    heavy_session(choosing)
    choosing.window.controls.lighter_button.click()
    assert choosing.window.controls.lighter_button.isChecked() and choosing.tray._lighter.isChecked()
    choosing.tray._lighter.trigger()
    settle(choosing, qapp)
    assert choosing.sessions.log[1:] == [("set_two_at_once", "lighter", 1), ("set_two_at_once", "accurate", 1)]
    assert not choosing.window.controls.lighter_button.isChecked()


def test_lighter_goes_back_while_its_model_waits_for_a_download(choosing, qapp):
    heavy_session(choosing)
    choosing.disk.gone.add(models.for_spoken("fr", lighter=True)[0].key)
    choosing.window.controls.lighter_button.click()
    assert choosing.asked and not choosing.window.controls.lighter_button.isChecked()
    settle(choosing, qapp)


def test_short_of_memory_falling_behind_offers_the_lighter_way_once_and_only_a_click_takes_it(choosing, qapp, monkeypatch):
    monkeypatch.setattr(controller, "short_of_memory", lambda: True)
    behind = StreamNotice(PC_AUDIO, FALLING_BEHIND, stream_message(FALLING_BEHIND, PC_AUDIO))
    choosing.notice(behind)  # nothing runs
    heavy_session(choosing)
    choosing.notice(behind)
    choosing.notice(behind)
    offers = [text for text in choosing.messages if "lighter model" in text]
    assert offers == ["PC audio is falling behind. This PC is short of memory. Click here to use one lighter model: "
                      "it needs less memory, with more mistakes."]
    assert choosing.settings["speech_models"]["two_at_once"] == "accurate"
    choosing.tray.message_clicked.emit()
    settle(choosing, qapp)
    assert choosing.settings["speech_models"]["two_at_once"] == "lighter"
    assert choosing.sessions.log[-1] == ("set_two_at_once", "lighter", 1)


def test_with_memory_to_spare_falling_behind_advises_one_source_and_a_click_changes_nothing(choosing, qapp, monkeypatch):
    """The lighter model is more work for the processor: it would make a slow PC slower (measured 2026-12-26)."""
    monkeypatch.setattr(controller, "short_of_memory", lambda: False)
    behind = StreamNotice(PC_AUDIO, FALLING_BEHIND, stream_message(FALLING_BEHIND, PC_AUDIO))
    heavy_session(choosing)
    choosing.notice(behind)
    choosing.notice(behind)
    advice = [text for text in choosing.messages if "Two languages at once" in text]
    assert len(advice) == 1 and "turning off PC audio or the microphone" in advice[0]
    choosing.tray.message_clicked.emit()
    settle(choosing, qapp)
    assert choosing.settings["speech_models"]["two_at_once"] == "accurate" and len(choosing.sessions.log) == 1


def test_falling_behind_offers_nothing_where_lighter_would_not_help(choosing, qapp):
    heavy_session(choosing, "lighter")
    behind = StreamNotice(PC_AUDIO, FALLING_BEHIND, stream_message(FALLING_BEHIND, PC_AUDIO))
    choosing.notice(behind)
    choosing.apply_setting("languages", MICROPHONE, EN_ZH)
    choosing.set_two_at_once("accurate")
    choosing.notice(behind)
    assert not [text for text in choosing.messages if "lighter model" in text or "Two languages" in text]
    settle(choosing, qapp)
