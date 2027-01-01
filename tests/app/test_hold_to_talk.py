"""Hold to talk in a session and in the app (docs/hold-to-talk.md): on, ready and off, by every way to switch."""

import copy
import queue
import time

import pytest

from realtime_subtitles.app import live as live_module
from realtime_subtitles.app.live import LiveSession
from realtime_subtitles.app.two_models import hearing
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.pipeline.hold_to_talk import HEARD, OPEN, WAITING
from realtime_subtitles.pipeline.session import SessionStarted, SourceSwitched
from realtime_subtitles.pipeline.stream_worker import LISTENING, StreamNotice
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui.spoken import SubtitleWords
from realtime_subtitles.ui.subtitle_model import HEARING_YOU, SOURCE_OFF, SubtitleModel
from tests.app.test_controller import app, settle  # noqa: F401
from tests.pipeline.test_hold_to_talk import Key, Voice
from tests.pipeline.test_stream_worker import RecordingEngine

HOLD = "Mic off: hold Right Ctrl to talk"


class Host:
    """Opens a microphone that always hears a voice, and remembers it."""

    def __init__(self):
        self.opened = []

    def opener(self, kind, name=""):
        def open_device():
            self.opened.append(Voice())
            return self.opened[-1]

        return open_device

    def close(self):
        pass


class Monitor:
    def __init__(self, on_change):
        pass

    start = stop = lambda self: None


@pytest.fixture
def session(monkeypatch):
    host, key, made = Host(), Key(), []
    monkeypatch.setattr(live_module, "AudioHost", lambda: host)
    monkeypatch.setattr(live_module, "DeviceMonitor", Monitor)
    monkeypatch.setattr(live_module, "key_down", key)

    def start(mic, hold):
        settings = copy.deepcopy(load_defaults())
        settings["sources"] = {PC_AUDIO: False, MICROPHONE: mic}
        settings["hold_to_talk"]["enabled"] = hold
        made.append(LiveSession(settings, lambda *heard: RecordingEngine(), queue.Queue()))
        made[-1].host, made[-1].key = host, key
        made[-1].start()
        time.sleep(0.05)
        return made[-1]

    yield start
    for one in made:
        one.stop()


def state(session):
    """How the microphone is: on, ready or off, by its device and its talk state."""
    time.sleep(0.05)
    if MICROPHONE not in session.sources:
        assert all(stream.closed for stream in session.host.opened)
        return "off"
    assert not session.host.opened[-1].closed
    return {OPEN: "on", WAITING: "ready", HEARD: "heard"}[session._talk.state()]


@pytest.mark.parametrize(("mic", "hold", "expected"), [
    (True, False, "on"), (True, True, "on"), (False, True, "ready"), (False, False, "off")])
def test_a_session_starts_in_the_state_the_settings_give(session, mic, hold, expected):
    assert state(session(mic, hold)) == expected


def test_every_change_while_it_runs(session):
    live = session(True, True)
    live.stop_source(MICROPHONE)
    assert state(live) == "ready"
    live.key.press()
    assert state(live) == "heard"
    live.start_source(MICROPHONE)
    assert state(live) == "on"
    live.stop_source(MICROPHONE)
    assert state(live) == "heard"  # the key is still down
    live.key.let_go()
    assert len(live.host.opened) == 1  # its device was never opened again: no first word is lost
    live.set_hold_to_talk("enabled", False)
    assert state(live) == "off"
    live.set_hold_to_talk("enabled", True)
    time.sleep(0.3)
    assert state(live) == "ready"
    live.set_hold_to_talk("key", "f8")
    live.key.press("f8")
    assert state(live) == "heard"


def test_with_the_microphone_on_the_switch_changes_nothing(session):
    live = session(True, False)
    live.set_hold_to_talk("enabled", True)
    assert state(live) == "on"
    live.set_hold_to_talk("enabled", False)
    assert state(live) == "on" and len(live.host.opened) == 1


def test_without_hold_to_talk_no_key_is_ever_asked_about(session):
    live = session(True, False)
    live.stop_source(MICROPHONE)
    assert state(live) == "off" and live.key.asked == []


def test_a_ready_microphone_keeps_its_speech_model():
    settings = copy.deepcopy(load_defaults())
    settings["sources"] = {PC_AUDIO: False, MICROPHONE: False}
    assert hearing(settings) == {}
    settings["hold_to_talk"]["enabled"] = True
    assert list(hearing(settings)) == [MICROPHONE]


# --- the app -----------------------------------------------------------------------------


def test_the_settings_and_the_tray_switch_it_and_a_running_session_follows(app, qapp):  # noqa: F811
    app.start()
    app.apply_setting("hold_to_talk", "enabled", True)
    assert app.tray._hold_to_talk.isChecked()
    app.tray._hold_to_talk.trigger()
    app.apply_setting("hold_to_talk", "key", "f8")
    settle(app, qapp)
    assert [what[:-1] for what in app.sessions.log if what[0] == "set_hold_to_talk"] == [
        ("set_hold_to_talk", "enabled", True), ("set_hold_to_talk", "enabled", False), ("set_hold_to_talk", "key", "f8")]
    assert [change for change in app.saved if change[0] == "hold_to_talk"] == [
        ("hold_to_talk", "enabled", True), ("hold_to_talk", "enabled", False), ("hold_to_talk", "key", "f8")]


def test_a_missing_speech_model_is_asked_for_first_and_declined_leaves_it_off(app, qapp):  # noqa: F811
    app.settings["sources"][MICROPHONE] = False
    app.start()
    settle(app, qapp)
    asked, told = [], []
    app.missing_model = lambda spoken, lighter: "the model"
    app.model_needed.connect(asked.append)
    app.setting_changed.connect(lambda *change: told.append(change))
    app.tray._hold_to_talk.trigger()
    assert asked == ["the model"] and not app.tray._hold_to_talk.isChecked()
    assert app.settings["hold_to_talk"]["enabled"] is False and ("hold_to_talk", "enabled", False) in told


# --- the marks ----------------------------------------------------------------------------


def shown(model):
    return [(mark.kind, mark.label) for mark in model.marks()]


def ready_model():
    model = SubtitleModel()
    model.handle(SessionStarted((), (PC_AUDIO, MICROPHONE)))
    model.handle(StreamNotice(MICROPHONE, LISTENING, ""))
    model.handle(StreamNotice(MICROPHONE, WAITING, HOLD))
    return model


def test_the_mark_follows_the_key_and_the_microphone():
    model = ready_model()
    assert shown(model) == [(SOURCE_OFF, HOLD)]
    model.handle(StreamNotice(MICROPHONE, HEARD, "Hearing you"))
    assert shown(model) == [(HEARING_YOU, "Hearing you")]
    model.handle(StreamNotice(MICROPHONE, OPEN, ""))
    assert shown(model) == []
    model.handle(StreamNotice(MICROPHONE, WAITING, HOLD))
    model.handle(SourceSwitched(MICROPHONE, False))
    assert shown(model) == [(SOURCE_OFF, "Mic off")]
    model.handle(SourceSwitched(MICROPHONE, True))
    assert shown(model) == []


def test_a_microphone_that_waits_for_the_key_is_not_said_to_listen():
    model = SubtitleModel()
    model.handle(SessionStarted((), (MICROPHONE,)))
    model.handle(StreamNotice(MICROPHONE, LISTENING, ""))
    assert [row.original for row in model.rows()] == ["Listening..."]
    model.handle(StreamNotice(MICROPHONE, WAITING, HOLD))
    assert model.rows() == []


def test_a_screen_reader_hears_that_it_waits_once_and_no_press(qapp, monkeypatch):
    from PySide6.QtWidgets import QWidget

    from realtime_subtitles.ui import spoken

    said, layer, model = [], QWidget(), ready_model()
    monkeypatch.setattr(spoken, "_tell", lambda widget, words: said.append(words))
    layer.show()
    words = SubtitleWords(layer)
    for kind, label in ((WAITING, HOLD), (HEARD, "Hearing you"), (WAITING, HOLD), (HEARD, "Hearing you")):
        model.handle(StreamNotice(MICROPHONE, kind, label))
        words.tell(model, {})
    assert said.count(HOLD) == 1 and "Hearing you" not in said
    layer.close()
