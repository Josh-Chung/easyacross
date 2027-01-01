"""One live session from the command line (M3): --session SECONDS.

Both sources listen through one PortAudio instance that restarts when
Windows' devices change (CA5); lines are cleaned while that setting is on,
and the echo guard drops microphone finals that repeat PC audio (CA6). Kept
lines and stream notices print as they come -- or, with show_text off, only
the notices and the counts, for a run whose words should not be seen.

Every device's format, volume and mute, and Windows' defaults, are read
before and after: a session must leave them as it found them (B3; the M3
gate). Each kept line goes to the chosen translator (M4), and its
translation, or a "not translated" mark, prints beneath it as it arrives.
The command line saves no files.

LiveSession holds what a session needs for its life; the app's sessions
run through it too, so both open and let go of the same things.
"""

import queue
import time
from concurrent.futures import Future
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Callable

from realtime_subtitles.audio.core_audio import AudioState, audio_state, run_on_com_thread
from realtime_subtitles.audio.device_monitor import DeviceMonitor
from realtime_subtitles.audio.devices import INPUT, LOOPBACK
from realtime_subtitles.audio.host import AudioHost
from realtime_subtitles.audio.own_sound_left_out import OwnSoundLeftOut, available
from realtime_subtitles.infra.key_state import key_down
from realtime_subtitles.infra.log import log_event, start_log_file
from realtime_subtitles.app.translate import chosen_provider, usage_file
from realtime_subtitles.app.two_models import hearing, opened, wants_lighter
from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.infra.wording import t
from realtime_subtitles.pipeline.coordinator import NOT_NEEDED, NOT_TRANSLATED, PENDING, TRANSLATED, Line
from realtime_subtitles.pipeline.echo_guard import EchoGuardSettings
from realtime_subtitles.pipeline.hold_to_talk import HoldToTalk
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.pipeline.session import Session, StreamPlan
from realtime_subtitles.pipeline.stream_worker import StreamNotice, source_label
from realtime_subtitles.pipeline.two_ways import TwoWays
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import EN_ZH, MICROPHONE, PC_AUDIO, SHORT_LABELS, Engine
from realtime_subtitles.recognition.sherpa_engine import create_engines
from realtime_subtitles.translation.choices import targets_now
from realtime_subtitles.translation.quota import Usage
from realtime_subtitles.translation.translator import RESUMED, TranslationNotice, Translator


@dataclass
class LiveReport:
    lines: dict[str, int] = field(default_factory=lambda: {PC_AUDIO: 0, MICROPHONE: 0})
    echoes_dropped: int = 0
    notices: list[str] = field(default_factory=list)
    device_changes: int = 0  # changes Windows reported during the session (plugging, a new default)
    changed: list[str] = field(default_factory=list)  # what differs on the devices after the session
    translating: bool = False
    translated: int = 0
    not_translated: int = 0


MakeEngine = Callable[[str, str, bool], Engine | Future]  # (source, what it speaks, the lighter way) -> its engine, now or later


def plan_for(source: str, settings: dict, host, make_engine: MakeEngine, own_voice: OwnVoice | None = None) -> StreamPlan:
    """How to open one source the settings switch on, and a way to make its engine (CA1, CA2). With the app's voice,
    PC audio can leave it out where Windows can (docs/read-aloud.md F5)."""
    make = partial(make_engine, source, *hearing(settings)[source])
    if source == PC_AUDIO:
        opener = host.opener(LOOPBACK)
        if own_voice is None or not available():
            return StreamPlan(PC_AUDIO, opener, make)
        return StreamPlan(PC_AUDIO, lambda: TwoWays(opener(), own_voice, OwnSoundLeftOut), make)
    microphone = settings["microphone"]
    return StreamPlan(MICROPHONE, host.opener(INPUT, microphone["device"]), make, microphone["input_channel"])


def plans_from(settings: dict, host, make_engine: MakeEngine, own_voice: OwnVoice | None = None) -> list[StreamPlan]:
    """The streams the settings switch on (CA1), each with a way to make its engine."""
    return [plan_for(source, settings, host, make_engine, own_voice) for source in (PC_AUDIO, MICROPHONE)
            if source in opened(settings)]


def echo_guard_from(settings: dict) -> EchoGuardSettings | None:
    """The Settings Contract's echo guard (row 9), or None while it is off."""
    guard = settings["echo_guard"]
    if not guard["enabled"]:
        return None
    return EchoGuardSettings(guard["min_similarity"], guard["window_seconds"], guard["short_final_units"])


def differences(before: AudioState, after: AudioState) -> list[str]:
    """What a session changed on the devices: always empty (B3)."""
    changed = ["Windows' default devices"] if before.defaults != after.defaults else []
    after_by_id = {device.endpoint_id: device for device in after.devices}
    for device in before.devices:
        later = after_by_id.get(device.endpoint_id)
        if later is not None:
            changed += [f"{device.name}: {name}" for name in ("format", "volume", "muted") if getattr(device, name) != getattr(later, name)]
    return changed


def show_item(item, report: LiveReport, show_text: bool, out) -> None:
    """One item from the session: a notice, a line as it first shows, or what became of its translation."""
    if isinstance(item, (StreamNotice, TranslationNotice)):
        report.notices.append(item.message)
        out(f"  ({item.message})")
        return
    if not isinstance(item, Line):
        return
    if item.status == PENDING or not report.translating:  # a line shows once
        report.lines[item.final.source] += 1
        if show_text:
            out(f"[{SHORT_LABELS[item.final.source]}] {item.final.text}")
    if not report.translating or item.status in (PENDING, NOT_NEEDED):
        return
    if item.status == TRANSLATED:
        report.translated += 1
    elif item.status == NOT_TRANSLATED:
        report.not_translated += 1
    if show_text:
        out(f"      -> {item.translation if item.status == TRANSLATED else '(not translated)'}")


class LiveSession:
    """One session with all it needs for its life: the audio host, the device monitor and the translator.

    The command line and the app both run sessions through it, so the two
    never differ in what is opened or in the order it is let go. start() and
    stop() block (stop for up to 5 seconds, SE3): the app calls them off its
    GUI thread.
    """

    def __init__(self, settings: dict, make_engine: MakeEngine, ui: queue.Queue, open_sinks: Callable = dict,
                 provider=None, usage: Usage | None = None, release: Callable[[str], None] = lambda source: None,
                 own_voice: OwnVoice | None = None):
        """settings: this session's own copy, which the changes below are made in. release(source): that source,
        which is off, needs no model."""
        self._settings, self._make_engine, self._ui = settings, make_engine, ui
        self.device_changes = 0  # changes Windows reported during the session (plugging, a new default)
        self._release = release
        self._own_voice = own_voice
        self._hears = hearing(settings)  # how each source's engine was made; one switched off keeps its own
        self._release_idle()
        self._talk = HoldToTalk(key_down)
        self._set_talk()
        self._host = AudioHost()
        self._monitor = DeviceMonitor(self._on_change)
        self._translator = None
        if provider is not None:
            self._translator = Translator(provider, targets_now(settings), usage=usage, notify=ui.put)
        self._session = Session(plans_from(settings, self._host, make_engine, own_voice), ui, open_sinks,
                                translate=self._translator and self._translator.translate,
                                echo_guard=echo_guard_from(settings), clean_up=settings["cleanup"]["repeats_and_fillers"],
                                mute_microphone=settings["echo_guard"]["mute_microphone_while_pc_plays"],
                                one_sentence=settings["lines"]["one_sentence_per_line"], own_voice=own_voice, talk=self._talk)

    def _on_change(self, old, new) -> None:
        started = time.monotonic()
        self._host.restart()
        self.device_changes += 1
        log_event("devices_changed", restart_ms=round((time.monotonic() - started) * 1000), active=len(new.active))

    @property
    def echoes_dropped(self) -> int:
        return self._session.echoes_dropped

    @property
    def sources(self) -> list[str]:
        return self._session.sources

    def start(self) -> None:
        if self._translator is not None:
            self._translator.start()
        self._monitor.start()
        self._session.start()
        log_event("session_started")

    def stop(self) -> None:
        """Waits a moment for pending translations (SE3), then lets go of everything."""
        try:
            self._session.stop()
        finally:
            if self._translator is not None:
                self._translator.stop()
            self._monitor.stop()
            self._host.close()
            log_event("session_stopped")

    def start_source(self, source: str) -> None:
        self._settings["sources"][source] = True
        self._set_talk()
        self._join(source)

    def _join(self, source: str) -> None:
        if source in self._session.sources:  # a microphone that was ready for hold to talk
            return
        self._fit(joining=source)  # the other source first: it may make room
        self._session.start_source(plan_for(source, self._settings, self._host, self._make_engine, self._own_voice))

    def stop_source(self, source: str) -> None:
        """The other source keeps its engine: a microphone muted for a moment must not make it wait for a model."""
        self._settings["sources"][source] = False
        self._set_talk()
        self._leave(source)

    def _leave(self, source: str) -> None:
        if source not in opened(self._settings):  # off, and not ready for hold to talk
            self._session.stop_source(source)

    def set_hold_to_talk(self, key: str, value) -> None:
        """A choice of the [hold_to_talk] settings (docs/hold-to-talk.md): a microphone that is off becomes ready, its
        device open and heard only while the key is down, or lets its device go."""
        self._settings["hold_to_talk"][key] = value
        self._set_talk()
        if MICROPHONE in opened(self._settings):
            self._join(MICROPHONE)
        else:
            self._leave(MICROPHONE)

    def _set_talk(self) -> None:
        self._talk.set(self._settings["sources"][MICROPHONE], self._settings["hold_to_talk"]["key"])

    def saving_off(self, name: str) -> None:
        self._session.saving_off(name)

    def set_one_sentence(self, on: bool) -> None:
        self._session.set_one_sentence(on)

    def set_language(self, key: str, value: str) -> None:
        """A choice of the [languages] settings, in a running session (issue #2, PRD F6): a source's new language
        reaches it at once, or when it is switched on; the languages lines go into hold from the next line."""
        languages = self._settings["languages"]
        if key not in self._settings["sources"]:
            languages[key] = value
            if self._translator is not None:
                self._translator.set_targets(targets_now(self._settings))
            return
        languages[key] = value
        if key in self._session.sources:
            self._fit()

    def set_two_at_once(self, choice: str) -> None:
        """Two languages at once (PRD F16): both sources change their engines now, if theirs is a heavy mix."""
        self._settings["speech_models"]["two_at_once"] = choice
        self._fit()

    def _fit(self, joining: str = "") -> None:
        """Another engine for each source that is now to be heard another way; joining makes its own."""
        self._release_idle()
        for source, heard in hearing(self._settings).items():
            changed = heard != self._hears.get(source)
            self._hears[source] = heard
            if changed and source != joining and source in self._session.sources:
                self._session.change_engine(source, self._make_engine(source, *heard))

    def _release_idle(self) -> None:
        """The lighter way keeps no model for a source that is off."""
        if wants_lighter(self._settings):
            for source in self._settings["sources"]:
                if source not in opened(self._settings):
                    self._release(source)

    def set_provider(self, provider) -> bool:
        """The user's switch (B2): from the next line of this session on; False if this session translates nothing."""
        if self._translator is None:
            return False
        self._translator.set_provider(provider)
        log_event("translation_switched", provider=provider.name)
        self._ui.put(TranslationNotice(RESUMED, t("Translation goes on with {provider}.", provider=provider.label)))
        return True


def run_live(seconds: float, settings: dict, engines: dict, show_text: bool = True, out=print,
             provider=None, usage: Usage | None = None) -> LiveReport:
    """Run one session for seconds (Ctrl+C ends it early); out(text) shows each line and notice.
    engines: each source's, ready.

    With a provider, each kept line is translated, and usage is counted."""
    report = LiveReport(translating=provider is not None)
    before = run_on_com_thread(audio_state)
    ui: queue.Queue = queue.Queue()
    live = LiveSession(settings, lambda source, spoken, lighter: engines[source], ui, provider=provider, usage=usage)

    def take(item) -> None:
        show_item(item, report, show_text, out)

    live.start()
    try:
        deadline = time.monotonic() + seconds
        while (left := deadline - time.monotonic()) > 0:
            try:
                take(ui.get(timeout=min(left, 0.2)))
            except queue.Empty:
                pass
    except KeyboardInterrupt:  # Ctrl+C ends the session early
        pass
    finally:
        live.stop()
    while not ui.empty():  # the open sentences Stop closed
        take(ui.get())
    report.echoes_dropped = live.echoes_dropped
    report.device_changes = live.device_changes
    report.changed = differences(before, run_on_com_thread(audio_state))
    return report


def describe(report: LiveReport, seconds: float, log_path: Path) -> str:
    lines = (f"Session of {seconds:g} s: {report.lines[PC_AUDIO]} {source_label(PC_AUDIO)} lines, "
             f"{report.lines[MICROPHONE]} {source_label(MICROPHONE).lower()} lines, {report.echoes_dropped} echoes dropped.")
    if report.device_changes:
        devices = (f"Devices changed {report.device_changes} time(s) during the session, so the before-and-after "
                   "check does not apply; run again without plugging anything to check it.")
    elif report.changed:
        devices = "DEVICES CHANGED BY THE SESSION: " + "; ".join(report.changed)
    else:
        devices = "Devices untouched: every device's format, volume and mute, and Windows' defaults, are as before."
    translated = []
    if report.translating:
        total = sum(report.lines.values())
        translated = [f"Translated {report.translated} of {total} lines; {report.not_translated} not translated."]
    return "\n".join([lines, *translated, devices, f"Log: {log_path}"])


def live_command(seconds: float, show_text: bool = True, out=print, translator: str | None = None, model: str = "",
                 region: str = "", base_url: str = "") -> tuple[str, int]:
    """--session: the report, and the exit code (1 if the session changed a device).

    translator names the provider; None takes the Settings Contract's (Microsoft)."""
    spec = models.load_model_spec()
    problems = models.check_files(spec, models.model_dir(spec))
    if problems:
        return f"Model files in {models.model_dir(spec)} are not usable: {'; '.join(problems)}", 1
    log_path = start_log_file(data_root() / "logs")
    engines = create_engines(spec.key, [PC_AUDIO, MICROPHONE], shared=True)
    settings = load_defaults()
    settings["languages"].update(pc_audio=EN_ZH, microphone=EN_ZH)  # what the default model hears
    provider, problem = chosen_provider(translator or settings["translator"]["provider"], model, region, base_url,
                                        in_terminal=True)
    if provider is None:
        out(f"  ({problem} Original subtitles continue without translation.)")
    report = run_live(seconds, settings, engines, show_text, out, provider, Usage(usage_file()) if provider else None)
    return describe(report, seconds, log_path), 1 if report.changed and not report.device_changes else 0
