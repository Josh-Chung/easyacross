"""The app's controller: the window, the tray, the hotkeys and the sessions (SE1-SE3, DI1-DI4).

Everything the user does arrives here on the GUI thread: the window's
buttons, the tray menu, a hotkey. Session work blocks -- opening devices,
and Stop waiting up to 5 seconds for translations (SE3) -- so it runs on one
background thread, one task at a time in the order asked: a Start pressed
while the last session is still stopping simply follows it. The window and
the tray answer at once. The live session is only ever touched on that
background thread.

Every switch the user flips is saved at once and read by the next Start
(SE2). A change made in the settings window takes the same paths: a look
setting reaches the live window at once (DI2); a switch acts as it does from
the tray; anything else -- a device, the save folder, the translator -- is
saved for the next Start. Mid-session, a saving switch turned on applies from the next session,
and says so; turned off, its file closes at once and its mark goes. A source
switched off lets go of its device at once; switched on, it joins the
session (DI4). One sentence per line reaches a running session at once, and
each stream applies it at the end of its line in progress.

A Start that finds a speech model missing or wrong asks for the download
window (PK3), naming the files to fetch. A spoken language chosen while the
app runs changes at once, also in a session; if its speech model is not on
this PC, the window asks, and the change waits: it is made by itself once the
model is there, and Not now drops it (issue #2, PRD F6). A source switched on
mid-session waits the same way.

The lookup hotkey (#7) is handed on as lookup_asked: lookups need no
session, and run in their own flow (app/lookups.py).

Lines that fall behind while two large models run bring one notice a
session (PRD F16). Where the PC is short of memory, its click changes to the
lighter way; elsewhere that would only add work, so it advises to turn one
source off. The app never changes anything by itself.

A source that detects its language and keeps to one that another model hears
better brings one question (language_offer.py, PRD F15): on the window, or as
a notice to click where the window is locked or hidden.

When the free limit pauses translation, its notice and a tray item offer
the switch window; nothing switches provider but the user's click there
(B2), and a switch reaches a running session at once.
"""

import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Iterable, Mapping

from PySide6.QtCore import QObject, Signal

from realtime_subtitles.app import reset
from realtime_subtitles.app.language_offer import LanguageOffers, Offer
from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.app.two_models import ACCURATE, LIGHTER, Heard, hearing, heavy, short_of_memory, wants_lighter
from realtime_subtitles.app.translate import provider_for as settings_provider
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.infra.wording import t
from realtime_subtitles.output.save_folder import SavingNotice, resolve
from realtime_subtitles.pipeline.session import on_launch
from realtime_subtitles.pipeline.stream_worker import FALLING_BEHIND, STOPPED, StreamNotice
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.choices import spoken_now, targets_now
from realtime_subtitles.translation.keys import provider_label
from realtime_subtitles.translation.translator import PAUSED, RESUMED, TranslationNotice
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.language_menu import language_name

HOTKEYS = ("start_stop_session", "show_hide_window", "toggle_microphone", "lookup")
SAVING = {"transcript": "transcript", "audio": "audio_file"}  # the switch -> its settings section
LOOK = ("theme", "font_family", "font_size", "background_opacity", "original_color", "translation_color")


class Controller(QObject):
    """Lives on the GUI thread."""

    message = Signal(str)  # words for the user; the tray shows them
    finished = Signal()  # after Quit: the session is stopped, the app may close
    setting_changed = Signal(str, str, object)  # every change saved, from anywhere: an open settings window follows
    hotkey_problem = Signal(str, str)  # a hotkey's name and why it was refused; empty once it is taken
    lookup_asked = Signal()  # the lookup hotkey (#7)
    running_changed = Signal(bool)  # a session started or stopped: settings that wait for the next Start say so
    offer_switch = Signal()  # B2: the user asked to see the paid providers; only their click in it switches
    model_needed = Signal(object)  # PK3: a ModelNotReady, for the download window
    _start_failed = Signal(int, str)

    def __init__(self, settings: dict, new_session: Callable, save: Callable, window, tray, hotkeys,
                 open_folder: Callable[[Path], None], default_folder: Path,
                 missing_model: Callable = lambda spoken, lighter: None, provider_for: Callable = settings_provider,
                 forget: Callable = lambda gone: None):
        super().__init__()
        self.settings = settings
        self.window, self.tray, self.hotkeys = window, tray, hotkeys
        self._new_session, self._save_setting, self._open_folder = new_session, save, open_folder
        self._default_folder = default_folder
        self._forget = forget  # (section, key) -> whether to drop that choice from the user's file
        self._resetting = False  # the file is written already: what applies now is not saved again
        self._reset_waiting: set[tuple[str, str]] = set()  # reset, but waiting for a speech model's download
        self.missing_model = missing_model  # (what a source speaks, the lighter way) -> a ModelNotReady, or None: at once
        self._waiting: list[tuple[str, str, object]] = []  # changes that wait for a speech model's download
        self._provider_for = provider_for  # (translator settings) -> (Provider or None, problem)
        self._paused = False  # free translation paused: the switch is on offer
        self._last_message = ""
        self._switch_message = None  # the paused notice last shown with its "click to switch" hint
        self._lighter_message = None  # this session's falling-behind notice that offers the lighter way
        self._advised = False  # this session's falling-behind notice is out
        self._offers = LanguageOffers()
        self._offer: Offer | None = None  # the question last asked
        self._offer_message = None  # its words, when it went out as a notice
        self.message.connect(self._said)
        self.running = False
        self.restarting = False  # Restart now: once finished, the app opens again
        self._generation = 0  # which Start a failure belongs to
        self._live = None  # the background thread's only
        self._tasks = ThreadPoolExecutor(max_workers=1, thread_name_prefix="session")
        self._start_failed.connect(self._on_start_failed)
        window.start_requested.connect(self.start)
        window.stop_requested.connect(self.stop)
        window.placement_changed.connect(self._placed)
        tray.start_stop.connect(self.toggle_session)
        tray.source_toggled.connect(lambda source, on: self.set_source(source, on))
        window.source_toggled.connect(lambda source, on: self.set_source(source, on))  # PC and Mic (issue #1)
        window.language_chosen.connect(lambda key, value: self.set_language(key, value))
        window.offer_accepted.connect(self._take_offer)
        window.offer_refused.connect(lambda: self._offers.refuse(self._offer))
        for asks in (window, tray):
            asks.lighter_toggled.connect(lambda on: self.set_two_at_once(LIGHTER if on else ACCURATE))
        tray.one_sentence_toggled.connect(lambda on: self.set_one_sentence(on))
        tray.window_shown_toggled.connect(lambda on: self.set_window_shown(on))
        tray.lock_toggled.connect(lambda on: self.set_locked(on))
        tray.reset_position.connect(window.reset_position)
        tray.transcript_toggled.connect(lambda on: self.set_saving("transcript", on))
        tray.audio_toggled.connect(lambda on: self.set_saving("audio", on))
        tray.lookups_saving_toggled.connect(lambda on: self.set_lookups_saving(on))
        tray.open_save_folder.connect(self.open_save_folder)
        tray.show_window.connect(self.show_window)
        tray.switch_asked.connect(self.offer_switch.emit)
        tray.message_clicked.connect(self._message_clicked)
        tray.quit.connect(self.quit)
        hotkeys.pressed.connect(self._hotkey)

    # --- the app's life -----------------------------------------------------------------

    def launch(self) -> None:
        """The window where it was, the hotkeys taken; a session only if asked for (SE1)."""
        self.window.set_locked(self.settings["window"]["locked"])
        self.window.place(self.settings.get("window_positions", {}))
        self.window.setVisible(self.settings["window"]["shown"])  # as it was left (#7)
        self.tray.icon.show()
        self.apply_hotkeys()
        self._show_state()
        on_launch(self.settings["session"]["start_at_launch"], self.start)

    def apply_hotkeys(self) -> None:
        for name in HOTKEYS:
            problem = self.hotkeys.register(name, self.settings["hotkeys"][name])
            if problem:
                self.message.emit(problem)
            self.hotkey_problem.emit(name, problem or "")

    def quit(self) -> None:
        """Stop the session (SE3), let go of the hotkeys, then finish."""
        self.stop()
        self.hotkeys.unregister_all()
        self._tasks.submit(self.finished.emit)  # after the stop, in order

    def restart(self) -> None:
        """Restart now (a new language): the Quit path, marked so the app opens again once it has finished."""
        self.restarting = True
        self.quit()

    def wait_idle(self, timeout: float = 30.0) -> None:
        """Returns once every task asked for so far is done."""
        self._tasks.submit(lambda: None).result(timeout)

    # --- sessions ------------------------------------------------------------------------

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._generation += 1
        self._lighter_message, self._advised = None, False
        self._offers.new_session()
        self.set_window_shown(True)  # a session shows its subtitles (#7, URD open point 8)
        self.window.set_running(True)
        self._show_state()
        self.running_changed.emit(True)
        self._tasks.submit(self._start_task, copy.deepcopy(self.settings), self._generation)

    def _start_task(self, settings: dict, generation: int) -> None:
        live = None
        try:
            live = self._new_session(settings, self.message.emit)
            live.start()
        except Exception as error:  # the model, the audio system: never a crash, always a word
            log_event("session_failed", error=type(error).__name__)
            if isinstance(error, ModelNotReady):
                self.model_needed.emit(error)
            if live is not None:
                try:
                    live.stop()
                except Exception:
                    pass
            self._start_failed.emit(generation, t("The session could not start: {error}", error=error))
            return
        self._live = live

    def _on_start_failed(self, generation: int, text: str) -> None:
        if generation == self._generation and self.running:
            self.running = False
            self.window.set_running(False)
            self._show_state()
            self.running_changed.emit(False)
        self.message.emit(text)

    def stop(self) -> None:
        if not self.running:
            return
        self.running = False
        self._withdraw_offer()
        self.window.set_running(False)  # the lines stay, dimmed (SE3)
        self._show_state()
        self.running_changed.emit(False)
        self._tasks.submit(self._stop_task)

    def _stop_task(self) -> None:
        live, self._live = self._live, None
        if live is not None:
            live.stop()

    def apply_setting(self, section: str, key: str, value) -> None:
        """A change made in the settings window."""
        if section == "sources":
            self.set_source(key, value)
        elif section in ("transcript", "audio_file") and key == "enabled":
            self.set_saving("transcript" if section == "transcript" else "audio", value)
        elif (section, key) == ("window", "locked"):
            self.set_locked(value)
        elif (section, key) == ("lookups", "save"):
            self.set_lookups_saving(value)
        elif (section, key) == ("lines", "one_sentence_per_line"):
            self.set_one_sentence(value)
        elif section == "hotkeys":
            self.set_hotkey(key, value)
        elif section == "languages":
            self.set_language(key, value)
        elif (section, key) == ("speech_models", "two_at_once"):
            self.set_two_at_once(value)
        else:
            self._remember(section, key, value)
            if section == "window":
                self._show_window_setting(key, value)

    def _show_window_setting(self, key: str, value) -> None:
        if key in LOOK:
            shown = self.settings["window"]
            self.window.set_look(theme.load_look(shown["theme"], shown))
            self.window.fit_height()
        elif key == "line_pairs":
            self.window.model.pairs = value
            self.window.fit_height()
            self.window.refresh()
        elif key == "show_source_mark":
            self.window.set_show_source_marks(value)

    def set_hotkey(self, name: str, text: str) -> None:
        """Taken and saved; refused, the old combination is taken back, so the hotkey keeps working (DI4)."""
        problem = self.hotkeys.register(name, text)
        if problem:
            self.hotkeys.register(name, self.settings["hotkeys"][name])
            self.hotkey_problem.emit(name, problem)
            return
        self._remember("hotkeys", name, text)
        self.hotkey_problem.emit(name, "")

    def toggle_session(self) -> None:
        self.stop() if self.running else self.start()

    # --- switches -----------------------------------------------------------------------

    def set_source(self, source: str, on: bool) -> None:
        change = ("sources", source, on)
        if self._must_wait(change, self._heard_after(change, source) if on and self.running else []):
            self.setting_changed.emit("sources", source, self.settings["sources"][source])  # the switch goes back
            self._show_state()
            return
        self._remember("sources", source, on)
        if not on:
            self._withdraw_offer(source)
        if self.running:
            self._tasks.submit(self._source_task, source, on)
        self._show_state()

    def _source_task(self, source: str, on: bool) -> None:
        if self._live is not None:
            (self._live.start_source if on else self._live.stop_source)(source)

    # --- languages and their speech models (issue #2) -------------------------------------

    def set_language(self, key: str, value: str) -> None:
        """A choice of the [languages] settings; key is a source, or where lines go: translate_into or second."""
        change = ("languages", key, value)
        if self._must_wait(change, self._heard_after(change, key) if key in self.settings["sources"] else []):
            return
        self._remember("languages", key, value)
        self._withdraw_offer(key)
        self._show_state()
        if self.running:
            self._tasks.submit(self._language_task, key, value)

    def _language_task(self, key: str, value: str) -> None:
        if self._live is not None:
            self._live.set_language(key, value)

    def set_two_at_once(self, choice: str) -> None:
        """Two languages at once (PRD F16): in a running session at once."""
        change = ("speech_models", "two_at_once", choice)
        if self._must_wait(change, self._heard_after(change)):
            self._show_state()  # the button goes back
            return
        self._remember(*change)
        self._show_state()
        if self.running:
            self._tasks.submit(self._two_at_once_task, choice)

    def _two_at_once_task(self, choice: str) -> None:
        if self._live is not None:
            self._live.set_two_at_once(choice)

    def _heard_after(self, change: tuple[str, str, object], source: str = "") -> list[Heard]:
        """What a change needs a speech model for: how its source will be heard, on or not, and both sources in
        a heavy mix that is heard the lighter way. With no source, every one that is on."""
        section, key, value = change
        return self._needs({**self.settings, section: {**self.settings[section], key: value}}, source)

    @staticmethod
    def _needs(after: dict, source: str = "") -> list[Heard]:
        heard = hearing(after)
        if not source:
            return list(heard.values())
        own = heard.get(source) or Heard(spoken_now(after, source), False)
        return [own] + [other for name, other in heard.items() if name != source and other.lighter]

    def _must_wait(self, change: tuple[str, str, object], heard: list[Heard]) -> bool:
        """Whether a change waits for the speech model of something it needs heard. It takes the place of an
        earlier one that waits for the same setting."""
        self._waiting = [waiting for waiting in self._waiting if waiting[:2] != change[:2]]
        if self._resetting:  # reset() has looked, with every change made
            return False
        needed = next((lacking for one in heard if (lacking := self.missing_model(*one))), None)
        if needed is None:
            return False
        self._waiting.append(change)
        self.model_needed.emit(needed)
        return True

    def ask_for_models(self) -> None:
        """At launch, and after each download: the next speech model a source that is on needs and lacks."""
        for heard in hearing(self.settings).values():
            if needed := self.missing_model(*heard):
                self.model_needed.emit(needed)
                return

    def model_ready(self) -> None:
        """A speech model is downloaded: what waited for it is done now, as if just asked."""
        waiting, self._waiting = self._waiting, []
        for change in waiting:
            self.apply_setting(*change)
        if not self._waiting:
            self.ask_for_models()

    def model_declined(self) -> None:
        """Not now: the changes that waited are dropped, and whatever shows them goes back to what holds."""
        waiting, self._waiting = self._waiting, []
        self._reset_waiting.clear()
        for section, key, _ in waiting:
            self.setting_changed.emit(section, key, self.settings[section][key])
        self._show_state()

    def set_saving(self, name: str, on: bool) -> None:
        """name: "transcript" or "audio"."""
        self._remember(SAVING[name], "enabled", on)
        if self.running:
            if on:
                self.message.emit(t("Saving the transcript applies from the next session.") if name == "transcript"
                                  else t("Saving audio applies from the next session."))
            else:
                self._tasks.submit(self._saving_off_task, name)
        self._show_state()

    def set_lookups_saving(self, on: bool) -> None:
        """Save lookups (#7): the lookup flow reads it at each lookup, so it applies from the next one, with or
        without a session."""
        self._remember("lookups", "save", on)
        self._show_state()

    def _saving_off_task(self, name: str) -> None:
        if self._live is not None:
            self._live.saving_off(name)

    def set_one_sentence(self, on: bool) -> None:
        """Settings Contract row 17: a running session applies it at the end of each stream's line in progress."""
        self._remember("lines", "one_sentence_per_line", on)
        if self.running:
            self._tasks.submit(self._one_sentence_task, on)
        self._show_state()

    def _one_sentence_task(self, on: bool) -> None:
        if self._live is not None:
            self._live.set_one_sentence(on)

    def set_locked(self, on: bool) -> None:
        self._remember("window", "locked", on)
        self.window.set_locked(on)
        self._show_state()

    def _placed(self, setup: str, rect: list) -> None:
        if rect != self.window.default_place():
            self._remember(reset.PLACES, setup, rect)
        elif self.settings.setdefault(reset.PLACES, {}).pop(setup, None) is not None:  # no choice of the user's
            self._save(lambda: self._forget(lambda section, key: (section, key) == (reset.PLACES, setup)))
            self.setting_changed.emit(reset.PLACES, setup, None)

    def _remember(self, section: str, key: str, value) -> None:
        self.settings.setdefault(section, {})[key] = value
        waited = (section, key) in self._reset_waiting
        self._reset_waiting.discard((section, key))
        if waited and (section, key) not in reset.changes(self.settings):  # its model is here, or it is chosen by hand
            self._save(lambda: self._forget(lambda *name: name == (section, key)))
        elif not self._resetting:
            self._save(lambda: self._save_setting(section, key, value))
        self.setting_changed.emit(section, key, value)

    def _save(self, write: Callable[[], None]) -> bool:
        try:
            write()
        except OSError as error:
            self.message.emit(t("Settings could not be saved: {error}", error=error.strerror or error))
            return False
        return True

    def reset(self, names: Iterable[tuple[str, str]] | None = None, labels: Mapping[tuple[str, str], str] = {}) -> bool:
        """Those settings back to their defaults, or every one and the window's place (issue #9). False: the file could
        not be written, and nothing has changed. labels: each setting's name, for the word on what waits."""
        names = None if names is None else set(names)
        changed = reset.changes(self.settings, names)
        after, held, needed = reset.after(self.settings, changed), [], None
        for (section, key), value in changed.items():  # as a click would: a source waits for its speech model
            if key in self.settings["sources"] and (section == "languages" or (section == "sources" and value and self.running)):
                lacking = next((lack for one in self._needs(after, key) if (lack := self.missing_model(*one))), None)
                if lacking is not None:
                    held.append((section, key, value))
                    needed = needed or lacking
        waits = {change[:2] for change in held}
        if not self._save(lambda: self._forget(lambda *name: name not in waits | reset.KEPT
                                               and (names is None or name in names))):
            return False
        log_event("settings_reset", all=names is None)
        for waiting in waits:
            changed.pop(waiting)
        self._waiting = [waiting for waiting in self._waiting if waiting[:2] not in waits | set(changed)] + held
        self._reset_waiting = waits
        self._resetting = True
        try:
            self._apply_reset(changed, everything=names is None)
        finally:
            self._resetting = False
        later = [labels[name] for name in changed if name in reset.NEXT_SESSION and name in labels]
        if self.running and later:
            self.message.emit(t("From the next session: {settings}.", settings=t(", ", context="list").join(later)))
        if needed is not None:
            self.model_needed.emit(needed)
        return True

    def _apply_reset(self, changed: dict[tuple[str, str], object], everything: bool) -> None:
        hotkeys = [(name, text) for (section, name), text in changed.items() if section == "hotkeys"]
        if hotkeys:  # all let go first: swapped, each would stand in another's way
            self.hotkeys.unregister_all()
            for name, text in hotkeys:
                self._remember("hotkeys", name, text)
            self.apply_hotkeys()
        for (section, key), value in changed.items():
            if (section, key) == ("window", "shown"):
                self.set_window_shown(value)
            elif section != "hotkeys":
                self.apply_setting(section, key, value)
        if everything:
            self.settings[reset.PLACES] = {}
            self.window.reset_position()
            self.setting_changed.emit(reset.PLACES, "", None)

    # --- the window, the folder, notices --------------------------------------------------

    def set_window_shown(self, on: bool) -> None:
        """Show subtitle window (#7): the tray switch, Ctrl+Alt+H, the tray icon and a Start all come here, so the
        window, the tray's check mark and the kept setting agree; the app starts with the window as it was left."""
        self.window.setVisible(on)
        if on:
            self.window.raise_()
        if self.settings["window"]["shown"] != on:
            self._remember("window", "shown", on)
        self._show_state()

    def show_window(self) -> None:
        self.set_window_shown(True)

    def toggle_window(self) -> None:
        self.set_window_shown(not self.window.isVisible())

    def _hotkey(self, name: str) -> None:
        if name == "start_stop_session":
            self.toggle_session()
        elif name == "show_hide_window":
            self.toggle_window()
        elif name == "toggle_microphone":
            self.set_source(MICROPHONE, not self.settings["sources"][MICROPHONE])
        elif name == "lookup":
            self.lookup_asked.emit()

    def open_save_folder(self) -> None:
        """The chosen folder; if it is gone, the default one, made if needed -- never the chosen one (SF3)."""
        chosen = resolve(self.settings["save_folder"]["path"])
        folder = chosen if chosen.is_dir() else self._default_folder
        folder.mkdir(parents=True, exist_ok=True)
        self._open_folder(folder)

    def notice(self, item) -> None:
        """A notice from the session (through the Qt adapter): the ones that need words reach the user."""
        paused = isinstance(item, TranslationNotice) and item.kind == PAUSED
        if isinstance(item, TranslationNotice) and item.kind in (PAUSED, RESUMED):
            self._set_paused(paused)
        if isinstance(item, (SavingNotice, TranslationNotice)) or (isinstance(item, StreamNotice) and item.kind == STOPPED):
            if paused:  # remembered whole: a click on it, in any language, offers the switch
                self._switch_message = t("{notice} Click here to switch to a paid translator.", notice=item.message)
            self.message.emit(self._switch_message if paused else item.message)

        if isinstance(item, StreamNotice) and item.kind == FALLING_BEHIND:
            self._advise(item)

    def _advise(self, notice: StreamNotice) -> None:
        """Two large models are too much for this PC now: said once a session; only a click changes it."""
        if not self.running or self._advised or not heavy(self.settings) or wants_lighter(self.settings):
            return
        self._advised = True
        if short_of_memory():
            self._lighter_message = t("{notice}. This PC is short of memory. Click here to use one lighter model: it "
                                      "needs less memory, with more mistakes.", notice=notice.message)
            self.message.emit(self._lighter_message)
        else:
            self.message.emit(t("{notice}. Two languages at once are too much for this PC now: turning off PC audio or "
                                "the microphone helps the other keep up.", notice=notice.message))

    def line(self, line) -> None:
        """A finished line, new or with its translation (through the Qt adapter): it may bring the question whether to
        switch to the language it is in (PRD F15)."""
        if not self.running or (offer := self._offers.line(line, asking=not self.window.offer.isHidden())) is None:
            return
        change = ("languages", *offer)
        if self._heard_after(change, offer.source)[0].lighter:  # the same model would go on hearing it
            return
        sounds = t("PC audio sounds like {language}.", language=language_name(offer.language)) \
            if offer.source == PC_AUDIO else t("The microphone sounds like {language}.", language=language_name(offer.language))
        self._offer = offer
        if self.window.locked or not self.window.isVisible():  # a click goes through it, or it is not there
            self._offer_message = t("{sounds} Click here to switch for better accuracy.", sounds=sounds)
            self.message.emit(self._offer_message)
        else:
            self.window.ask_offer(t("{sounds} Switch for better accuracy?", sounds=sounds))

    def _take_offer(self) -> None:
        offer, self._offer, self._offer_message = self._offer, None, None
        self.set_language(offer.source, offer.language)

    def _withdraw_offer(self, source: str = "") -> None:
        """The question no longer holds: this source changed, or, with none named, the session stopped."""
        if source:
            self._offers.forget(source)
        if self._offer and source in ("", self._offer.source):
            self._offer = self._offer_message = None
            self.window.offer.withdraw()

    def switch_translator(self, provider: str) -> None:
        """The user's click in the switch window (B2): this provider from now on, at once in a running session."""
        built, problem = self._provider_for({**self.settings["translator"], "provider": provider})
        if built is None:
            self.message.emit(problem)
            return
        self._remember("translator", "provider", provider)
        self._set_paused(False)
        if self.running:
            self._tasks.submit(self._switch_task, built)
        else:
            self.message.emit(t("{provider} applies from the next session.", provider=provider_label(provider)))

    def _switch_task(self, built) -> None:
        if self._live is not None and not self._live.set_provider(built):  # this session was started untranslated
            self.message.emit(t("{provider} applies from the next session.", provider=built.label))

    def _set_paused(self, paused: bool) -> None:
        self._paused = paused
        self.tray.set_paused(paused)

    def _said(self, text: str) -> None:
        self._last_message = text

    def _message_clicked(self) -> None:
        if self._paused and self._last_message == self._switch_message:
            self.offer_switch.emit()
        elif self.running and self._last_message == self._lighter_message:
            self.set_two_at_once(LIGHTER)
        elif self.running and self._offer and self._last_message == self._offer_message:
            self._take_offer()

    def _show_state(self) -> None:
        self.window.set_languages({source: spoken_now(self.settings, source) for source in (PC_AUDIO, MICROPHONE)},
                                  targets_now(self.settings).yours)
        mixed = heavy(self.settings)
        lighter = mixed and wants_lighter(self.settings)
        self.window.set_lighter(mixed and self.running, lighter)
        self.tray.set_lighter(mixed, lighter)
        self.window.set_sources(self.settings["sources"])
        self.tray.set_state(self.running, self.settings["sources"], self.settings["window"]["locked"],
                            self.settings["transcript"]["enabled"], self.settings["audio_file"]["enabled"],
                            self.settings["lines"]["one_sentence_per_line"], self.settings["lookups"]["save"],
                            self.settings["window"]["shown"])
