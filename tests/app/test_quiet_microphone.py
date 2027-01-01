"""The microphone turns itself off after a time without words (docs/microphone-off-by-itself.md). The clock is set here,
so nothing waits for minutes."""

import copy
from dataclasses import replace

import pytest

from realtime_subtitles.app.presets import SETTINGS
from realtime_subtitles.pipeline.coordinator import TRANSLATED, Line, SentenceClosed
from realtime_subtitles.pipeline.session import SessionStarted, SourceSwitched
from realtime_subtitles.pipeline.stream_worker import DISCONNECTED, LISTENING, LOADING, READY, StreamNotice
from realtime_subtitles.recognition.engine import FINAL, MICROPHONE, PARTIAL, PC_AUDIO, RecognitionEvent
from tests.app.test_controller import app, settle  # noqa: F401

MINUTE = 60.0


class Quiet:
    """A running session, its clock in the test's hand, with what its streams tell the window."""

    def __init__(self, controller, qapp):
        self.controller, self.qapp, self.now, self.number = controller, qapp, 1000.0, 0
        controller._quiet.clock = lambda: self.now
        controller.settings["microphone"]["off_after_minutes"] = 5
        controller.window.set_locked(False)

    def tell(self, *items):
        for item in items:
            self.controller.window.model.handle(item)

    def notice(self, kind, source=MICROPHONE):
        self.tell(StreamNotice(source, kind, kind))

    def start(self, loading=False):
        self.controller.start()
        settle(self.controller, self.qapp)
        self.tell(SessionStarted((), (PC_AUDIO, MICROPHONE)))
        if loading:
            self.notice(LOADING)
        self.notice(LISTENING)
        self.controller._quiet.look()

    def line(self, source=MICROPHONE):
        self.number += 1
        line = Line(self.number, RecognitionEvent(FINAL, "words", source, 0.0, 1.0, ""))
        self.tell(line)
        return line

    def after(self, seconds):
        """The clock goes on, and the timer looks once, as it does each second."""
        self.now += seconds
        self.controller._quiet.look()
        settle(self.controller, self.qapp)
        return self.is_off()

    def is_off(self):
        return self.switched().count("stop_source") > self.switched().count("start_source")

    def switched(self):
        return [what[0] for what in self.controller.sessions.log if what[0].endswith("_source")]

    def shown(self):
        """The microphone in the window and in the tray."""
        return [self.controller.window.controls.source_buttons[MICROPHONE].isChecked(), self.controller.tray._sources[MICROPHONE].isChecked()]


@pytest.fixture
def quiet(app, qapp):  # noqa: F811
    return Quiet(app, qapp)


@pytest.fixture
def resting(quiet):
    quiet.start()
    assert quiet.after(5 * MINUTE)
    return quiet


# --- when ------------------------------------------------------------------------------


def test_without_a_line_it_turns_off_at_the_time_and_not_before_and_once(quiet):
    quiet.start()
    assert not quiet.after(5 * MINUTE - 1)
    assert quiet.after(1)
    quiet.after(1), quiet.after(5 * MINUTE)
    assert quiet.switched() == ["stop_source"]


def test_a_new_line_starts_the_time_again_and_its_translation_does_not(quiet):
    quiet.start()
    quiet.after(4 * MINUTE)
    line = quiet.line()
    assert not quiet.after(1) and not quiet.after(4 * MINUTE)
    quiet.tell(replace(line, translation="...", status=TRANSLATED))
    assert quiet.after(MINUTE)


def test_pc_audio_s_lines_and_an_echo_do_not_start_it_again(quiet):
    quiet.start()
    quiet.after(4 * MINUTE)
    quiet.line(PC_AUDIO)
    quiet.tell(RecognitionEvent(PARTIAL, "an echo", MICROPHONE, 0.0, 1.0, ""), SentenceClosed(MICROPHONE))
    assert quiet.after(MINUTE)


def test_a_sentence_in_progress_is_never_cut_off(quiet):
    quiet.start()
    quiet.after(4 * MINUTE)
    quiet.tell(RecognitionEvent(PARTIAL, "so what I", MICROPHONE, 0.0, 1.0, ""))
    assert not quiet.after(2 * MINUTE)
    quiet.line()
    assert not quiet.after(1) and not quiet.after(4 * MINUTE) and quiet.after(MINUTE)


def test_it_counts_from_the_moment_the_microphone_hears(quiet):
    quiet.start(loading=True)
    assert not quiet.after(20 * MINUTE)
    quiet.notice(READY)
    assert not quiet.after(1) and not quiet.after(4 * MINUTE)
    quiet.notice(DISCONNECTED), quiet.notice(LISTENING)  # its cable: no new start
    assert quiet.after(MINUTE)


@pytest.mark.parametrize("minutes", [0, 7, -5, None, "5", True, [5]])
def test_never_and_a_number_that_is_no_choice_leave_it_on(quiet, minutes):
    quiet.controller.settings["microphone"]["off_after_minutes"] = minutes
    quiet.start()
    assert not quiet.after(600 * MINUTE)


def test_the_choice_applies_to_the_running_session_from_its_last_line(quiet):
    quiet.controller.settings["microphone"]["off_after_minutes"] = 0
    quiet.start()
    quiet.after(3 * MINUTE)
    quiet.controller.apply_setting("microphone", "off_after_minutes", 5)
    assert not quiet.after(MINUTE) and quiet.after(MINUTE)


def test_a_microphone_switched_off_by_hand_and_a_stopped_session_are_left_alone(quiet):
    quiet.start()
    quiet.controller.set_source(MICROPHONE, False)
    quiet.tell(SourceSwitched(MICROPHONE, False))
    quiet.after(10 * MINUTE)
    assert quiet.switched() == ["stop_source"] and quiet.controller.window.microphone_off.isHidden()
    quiet.controller.stop()
    quiet.after(10 * MINUTE)
    assert quiet.switched() == ["stop_source"] and quiet.controller.settings["sources"][MICROPHONE] is False


# --- what it changes --------------------------------------------------------------------


def test_everything_shows_it_off_and_the_user_s_choice_stays_on(quiet):
    told = []
    quiet.controller.setting_changed.connect(lambda *change: told.append(change))
    quiet.start()
    quiet.controller.saved.clear(), told.clear()
    quiet.after(5 * MINUTE)
    assert quiet.shown() == [False, False] and told == [("sources", MICROPHONE, False)]  # an open Settings window too
    assert quiet.controller.settings["sources"][MICROPHONE] is True and quiet.controller.saved == []
    assert ("sources", MICROPHONE) in SETTINGS  # a preset saved now reads these settings, so it has it on


def test_stop_ends_it_and_the_next_start_opens_the_microphone(resting):
    told = []
    resting.controller.setting_changed.connect(lambda *change: told.append(change))
    resting.controller.stop()
    assert resting.shown() == [True, True] and ("sources", MICROPHONE, True) in told
    resting.controller.start()
    settle(resting.controller, resting.qapp)
    assert resting.controller.sessions.made[-1].settings["sources"][MICROPHONE] is True


WAYS_ON = {
    "the message": lambda app: app.window.microphone_off.switch_button.click(),
    "Mic": lambda app: app.window.controls.source_buttons[MICROPHONE].click(),
    "the tray": lambda app: app.tray._sources[MICROPHONE].trigger(),
    "Settings": lambda app: app.apply_setting("sources", MICROPHONE, True),
    "the hotkey": lambda app: app.hotkeys.pressed.emit("toggle_microphone"),
}


@pytest.mark.parametrize("way", WAYS_ON)
def test_each_way_turns_it_on_and_the_time_starts_from_zero(resting, way):
    resting.tell(SourceSwitched(MICROPHONE, False))
    WAYS_ON[way](resting.controller)
    settle(resting.controller, resting.qapp)
    assert resting.switched() == ["stop_source", "start_source"] and resting.shown() == [True, True]
    assert resting.controller.window.microphone_off.isHidden()
    resting.tell(SourceSwitched(MICROPHONE, True))
    assert not resting.after(20 * MINUTE)  # its device is not open yet
    resting.notice(LISTENING)
    assert not resting.after(1) and not resting.after(5 * MINUTE - 1) and resting.after(1)


# --- the message ------------------------------------------------------------------------


def test_the_window_says_it_and_keeps_saying_it(resting):
    bar = resting.controller.window.microphone_off
    assert bar.isVisible() and bar.words.text() == "The microphone turned off after 5 minutes without words."
    assert [bar.switch_button.text(), bar.no_button.text()] == ["Turn on", "OK"]
    assert not bar._timer.isActive() and resting.controller.messages == []
    bar.no_button.click()
    assert bar.isHidden() and resting.is_off()


def test_it_goes_at_stop(resting):
    resting.controller.stop()
    assert resting.controller.window.microphone_off.isHidden()


@pytest.mark.parametrize("why", ["locked", "hidden", "another message"])
def test_where_the_window_cannot_ask_a_notice_does_and_its_click_turns_it_on(quiet, why):
    quiet.start()
    window = quiet.controller.window
    {"locked": lambda: quiet.controller.set_locked(True), "hidden": lambda: quiet.controller.set_window_shown(False),
     "another message": lambda: window.show_no_translator("No key.")}[why]()
    quiet.after(5 * MINUTE)
    assert window.microphone_off.isHidden()
    assert quiet.controller.messages == ["The microphone turned off after 5 minutes without words. Click here to turn it on."]
    quiet.controller.tray.message_clicked.emit()
    settle(quiet.controller, quiet.qapp)
    assert quiet.switched() == ["stop_source", "start_source"]
    quiet.controller.tray.message_clicked.emit()  # an old notice: nothing more
    settle(quiet.controller, quiet.qapp)
    assert quiet.switched() == ["stop_source", "start_source"]


def test_an_old_notice_does_nothing_after_stop(quiet):
    quiet.start()
    quiet.controller.set_locked(True)
    quiet.after(5 * MINUTE)
    quiet.controller.stop()
    before = copy.deepcopy(quiet.controller.saved)
    quiet.controller.tray.message_clicked.emit()
    assert quiet.controller.saved == before
