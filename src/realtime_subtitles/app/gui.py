"""The desktop app: the subtitle window, the tray, and the sessions behind them (M5).

Running the program with no command opens it. It starts stopped, holding no
device (SE1). A speech model loads when a source first needs it, while that
source's row says so (app/speech_models.py); every later session reuses it
with fresh decoders, and loads it again only when the recognition threads or
the line-closing silence has changed (Settings Contract rows 18 and 19).
Without a speech model its sources need, the app opens the download window at
launch, and again at any Start (PK3). Settings are the user's own
file over the defaults, and every change is saved at once. Files open at Start only while their saving switch
is on (TF1, AF1, SE2), and one session's files share one name (SF1).
"""

import os
import queue
import sys
from datetime import datetime
from functools import cache, partial
from pathlib import Path
from typing import Callable

from realtime_subtitles.app.live import LiveSession
from realtime_subtitles.app.speech_models import SpeechModels
from realtime_subtitles.app.two_models import hearing
from realtime_subtitles.app.translate import provider_for, usage_file
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.infra.wording import t
from realtime_subtitles.output.audio_file import AUDIO, AudioFile
from realtime_subtitles.output.lookups_file import LookupsFile
from realtime_subtitles.output.save_folder import resolve, session_name
from realtime_subtitles.output.transcript import TranscriptFiles
from realtime_subtitles.translation.quota import Usage


def open_sinks(settings: dict, notify, default_folder: Path) -> dict:
    """The files the saving switches ask for, opened now, at Start (SE2); none while saving is off (TF1, AF1)."""
    transcript, sinks = settings["transcript"], {}
    if not (transcript["enabled"] and (transcript["plain_text"] or transcript["srt"])) and not settings["audio_file"]["enabled"]:
        return sinks
    chosen, started = resolve(settings["save_folder"]["path"]), datetime.now()
    name = cache(session_name)  # asked once per folder and time, so the session's files share the answer
    if transcript["enabled"] and (transcript["plain_text"] or transcript["srt"]):
        sinks["transcript"] = TranscriptFiles(chosen, default_folder, started, transcript["plain_text"], transcript["srt"],
                                              notify=notify, name=name)
    if settings["audio_file"]["enabled"]:
        sinks[AUDIO] = AudioFile(chosen, default_folder, started, notify=notify, name=name,
                                 quality=settings["audio_file"]["quality"])
    return sinks


def session_maker(ui: queue.Queue, speech: SpeechModels, default_folder: Path, usage: Usage | None, own_voice=None):
    """new_session(settings, tell) for the controller: one LiveSession, its translator chosen now. It is made only
    while the speech model of every source that is on is on this PC; loading one is never waited for.

    Every session counts into the one usage counter the app made: each counter
    reads the counts file once and writes its whole copy back, so two would
    lose each other's counts (#7: lookups count into it too).
    """

    def new_session(settings: dict, tell_no_translator) -> LiveSession:
        for heard in hearing(settings).values():
            if unusable := speech.missing(*heard):
                raise unusable
        recognition = settings["recognition"]
        speech.use(recognition["threads"], recognition["line_closing_silence"])
        provider, problem = provider_for(settings["translator"])
        if provider is None:
            tell_no_translator(problem)
        return LiveSession(settings, speech.engine, ui, open_sinks=partial(open_sinks, settings, ui.put, default_folder),
                           provider=provider, usage=usage, release=speech.release, own_voice=own_voice)

    return new_session


def start_interface_language(app, settings: dict):
    """Pick the run's interface language and load its words (issue #5); Qt's own standard buttons follow through
    Qt's Chinese catalog, whose translator is returned -- None in English."""
    from PySide6.QtCore import QLibraryInfo, QTranslator

    from realtime_subtitles.infra import wording
    from realtime_subtitles.infra.display_language import pick_language, windows_display_language

    language = pick_language(settings["interface"]["language"], windows_display_language())
    wording.use(language)
    if language == wording.ENGLISH:
        return None
    translator = QTranslator(app)
    qt_catalog = {wording.SIMPLIFIED: "qtbase_zh_CN", wording.TRADITIONAL: "qtbase_zh_TW"}[language]
    if translator.load(qt_catalog, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    return translator


GONE_MS = 60  # a window just closed has left the screen by then
MENU_GONE_MS = 300  # the tray's menu fades out
OFFER_WATCH_MS = 25  # the copy offer's watch: a click or a key press is held longer than this


class LookupLink:
    """Joins the lookup hotkey, the flow and the popup (#7): the program in front is remembered as a lookup
    begins, the popup opens by the pointer at the lookup's first state and takes the keyboard once the selection
    is read, and Esc gives the keyboard back. The copy offer leaves the keyboard with the program (in WeChat a
    copy after an offer that took it copied nothing, Josh, 2026-12-19), so the offer cannot close by losing the
    keyboard: while it waits, the link watches for Esc, a click elsewhere or another program in front. Each
    translation the popup shows goes into the lookup history (F5)."""

    def __init__(self, lookups, popup, pointer=None, foreground=None, give_focus=None, key_down=None, history=None):
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QCursor

        from realtime_subtitles.ui import foreground as front

        self._lookups, self._popup = lookups, popup
        self._pointer = pointer or QCursor.pos
        self._foreground = foreground or front.foreground_window
        self._give_focus = give_focus or front.give_focus
        self._key_down = key_down or front.key_down
        self._history = history
        self._source = 0
        self._box = None  # where the newest lookup's box was drawn on the screen; the popup stays beside it
        self._has_keyboard = True  # no lookup yet
        self._held: set[int] = set()
        self._offer_watch = QTimer()
        self._offer_watch.setInterval(OFFER_WATCH_MS)
        self._offer_watch.timeout.connect(self.check_offer)

    def look_up_screen(self, missing, offer, box, delay_ms: int = 0) -> None:
        """Draw a box on the screen and look its text up. missing(): the models that lack; offer(them): the download
        window. delay_ms: the tray's menu needs a moment to leave the picture."""
        from PySide6.QtCore import QTimer

        if lacking := missing():
            offer(lacking)
            return
        self._offer_watch.stop()  # a copy offer, answered by drawing instead
        if self._popup.isVisible():  # it may be in front itself: the program it opened for is still the one to go back to
            self._popup.withdraw()
            delay_ms = max(delay_ms, GONE_MS)
        else:
            self._source = self._foreground()
        QTimer.singleShot(delay_ms, box.open)

    def look_up_picture(self, picture, place) -> None:
        """place: the box on the screen, a QRect."""
        self._box = place
        self._lookups.look_up_picture(picture)

    def look_up(self) -> None:
        """The hotkey came: note the program in front, to give the keyboard back to, and look up its selection."""
        self._source, self._box = self._foreground(), None
        self._lookups.look_up(self._source)

    def show(self, state) -> None:
        """While the selection is read, by UI Automation or by copying, and while the copy offer waits, the
        program keeps the keyboard."""
        from realtime_subtitles.app.lookups import ASK_COPY, COPYING, READING, TRANSLATED

        program_keeps = (READING, ASK_COPY, COPYING)
        if state.kind == TRANSLATED and self._history is not None:
            self._history.add(state.text, state.translation, state.language, state.into, state.hidden)
        if state.kind == READING:
            self._popup.open_at(self._pointer(), self._box)
        if state.kind in program_keeps:
            self._has_keyboard = False
        self._popup.show_state(state)
        if state.kind == ASK_COPY:
            self._held = self._pressed()  # held as the offer opens: not an answer to it
            self._offer_watch.start()
        else:
            self._offer_watch.stop()
        if not self._has_keyboard and state.kind not in program_keeps:
            self._popup.take_keyboard()
            self._has_keyboard = True

    def watching_offer(self) -> bool:
        """Whether a copy offer waits, watched for Esc, a click outside the popup or another program in front."""
        return self._offer_watch.isActive()

    def check_offer(self) -> None:
        """Esc, a click outside the popup or another program in front withdraws the waiting offer."""
        from realtime_subtitles.ui import foreground as front

        held = self._pressed()
        pressed, self._held = held - self._held, held
        in_front = self._foreground()
        clicked = bool(pressed & {front.VK_LBUTTON, front.VK_RBUTTON}) and not self._popup.covers(self._pointer())
        if front.VK_ESCAPE in pressed or clicked or in_front not in (0, self._source):
            self._offer_watch.stop()
            self._popup.withdraw()

    def _pressed(self) -> set[int]:
        from realtime_subtitles.ui import foreground as front

        return {code for code in (front.VK_LBUTTON, front.VK_RBUTTON, front.VK_ESCAPE) if self._key_down(code)}

    def give_back(self) -> None:
        """Give the keyboard back to the program the lookup came from."""
        self._give_focus(self._source)


RESTART = 75  # run_app's answer after Restart now, a code Qt never gives itself: main opens the app again


UPDATE = 76  # the same, to start the installer that is ready (docs/app-updates.md F5)


def hidden_words(hotkey: str) -> str:
    """What hiding the subtitle window does, for the Hide button and the notice at its first click."""
    return t("The app keeps running in the tray, and so does a session. {hotkey} or a click on the tray icon brings the "
             "window back.", hotkey=hotkey)


def run_app(argv: list[str] | None = None, by_windows: bool = False,
            listen: Callable[[Callable[[], None]], None] = lambda asked: None) -> int:
    """Open the app; returns when the user quits, with RESTART after Restart now and
    UPDATE when an installer is to start. by_windows: Windows started it at
    sign-in. listen(asked): calls asked each time the user opens the app again."""
    from PySide6.QtWidgets import QApplication

    from realtime_subtitles.app.controller import Controller
    from realtime_subtitles.app.lookup_study import LookupStudy
    from realtime_subtitles.app.lookups import Lookups
    from realtime_subtitles.app.preset_actions import PresetActions
    from realtime_subtitles.app.presets import Presets
    from realtime_subtitles.app.natural_voice import NaturalEnglish
    from realtime_subtitles.app.read_aloud import ReadAloud, connect_natural_voice
    from realtime_subtitles.app.review_reminder import ReviewReminder
    from realtime_subtitles.app.screen_text import ScreenText
    from realtime_subtitles.app.updates import Updates
    from realtime_subtitles.infra.log import log_event, start_log_file
    from realtime_subtitles.infra.paths import data_root
    from realtime_subtitles.infra.presets_file import presets_path
    from realtime_subtitles.infra.settings import forget_choices, load_settings, save_choices, save_setting, user_settings_path
    from realtime_subtitles.infra.told import Told
    from realtime_subtitles.infra.windows_startup import WindowsStartup, installed_program
    from realtime_subtitles.infra.windows_text_size import text_scale
    from realtime_subtitles.lookup.history import LookupHistory
    from realtime_subtitles.pipeline.own_voice import OwnVoice
    from realtime_subtitles.ui import text_size, theme
    from realtime_subtitles.ui.button_keys import EnterPresses
    from realtime_subtitles.ui.hotkeys import HotkeyHost
    from realtime_subtitles.ui.lookup_history import LookupHistoryWindow
    from realtime_subtitles.ui.lookup_popup import LookupPopup
    from realtime_subtitles.ui.model_download_window import ModelDownloadWindow
    from realtime_subtitles.ui.qt_bridge import OpenedAgain, UiPump
    from realtime_subtitles.ui.screen_box import ScreenBox
    from realtime_subtitles.ui.settings_window import SettingsWindow
    from realtime_subtitles.ui.subtitle_model import SubtitleModel
    from realtime_subtitles.ui.subtitle_window import SubtitleWindow
    from realtime_subtitles.ui.switch_translator import SwitchTranslatorWindow
    from realtime_subtitles.ui.test_my_pc_window import TestMyPcWindow
    from realtime_subtitles.ui.tray import APP_NAME, Tray, app_icon
    from realtime_subtitles.ui.typeface import load_bundled_fonts
    from realtime_subtitles.ui.focus_ring import FocusRing
    from realtime_subtitles.ui.update_window import UpdateWindow
    from realtime_subtitles.ui.window_icon import give_class_icon
    from realtime_subtitles.updates import install
    from realtime_subtitles.updates.kept import Kept

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)  # it lives in the tray
    start_log_file(data_root() / "logs")
    load_bundled_fonts()
    give_class_icon(app_icon())
    text_size.follow(text_scale(), text_size.smallest_room())  # before any window is built
    ring, enter = FocusRing(), EnterPresses()  # noqa: F841 -- kept while the app runs
    settings, startup = load_settings(), WindowsStartup(installed_program())
    settings.setdefault("startup", {})["with_windows"] = startup.on()  # Windows keeps this one, not the settings file
    log_event("app_started", by_windows=by_windows)
    start_interface_language(app, settings)  # before any window is built: each takes its words as it is made
    shown = settings["window"]
    model = SubtitleModel(pairs=shown["line_pairs"])
    window = SubtitleWindow(model, theme.load_look(shown["theme"], shown), shown["show_source_mark"])
    tray, hotkeys, ui = Tray(), HotkeyHost(), queue.Queue()
    default_folder = resolve(load_defaults()["save_folder"]["path"])
    usage = Usage(usage_file())  # one for the whole app: sessions and lookups count into it (#7)
    own_voice = OwnVoice()  # one for the whole app: every session keeps from hearing it (docs/read-aloud.md)
    natural = NaturalEnglish(settings["lookups"]["natural_voice"])  # loads at the first reading (docs/natural-voice.md)
    aloud = ReadAloud(own_voice, settings["lookups"]["read_slowly"], natural=natural,
                      refused=settings["lookups"]["natural_voice_refused"])
    speech = SpeechModels(on_unusable=lambda found: controller.model_needed.emit(found))

    def save(section: str, key: str, value) -> None:
        startup.set(value) if section == "startup" else save_setting(section, key, value)

    def forget(gone: Callable[[str, str], bool]) -> None:
        if gone("startup", "with_windows"):
            startup.set(False)
        forget_choices(gone)

    controller = Controller(settings, session_maker(ui, speech, default_folder, usage, own_voice), save,
                            window, tray, hotkeys, os.startfile, default_folder, speech.missing, forget=forget,
                            save_many=save_choices)
    screen_text = ScreenText()  # its models load at the first use (docs/screen-lookup.md)
    lookups = Lookups(settings, ui.put, usage, notify=ui.put, read_picture=screen_text.read,
                      remember=controller.apply_setting,  # the copy offer's answer, kept and shown in settings
                      save_lookup=LookupsFile(default_folder, notify=ui.put).add)  # while Save lookups is on
    history = LookupHistory(changed=lambda: study.lookups_changed.emit())  # memory only (B1)
    study = LookupStudy(settings, history, default_folder, user_settings_path().parent)  # docs/lookup-study.md
    study.turn_on_asked.connect(lambda: controller.apply_setting("lookups", "save", True))
    controller.setting_changed.connect(study.setting_changed)
    study.failed.connect(controller.message)
    popup = LookupPopup(give_back=lambda: link.give_back(), aloud=aloud,
                        screen_hotkey=lambda: settings["hotkeys"]["screen_lookup"], study=study)
    history_window = LookupHistoryWindow(aloud=aloud, study=study)
    study.lookups_changed.connect(lambda: history_window.show_lookups(study.lookups()))
    history_window.folder_asked.connect(controller.open_save_folder)
    history_window.clear_asked.connect(history.clear)
    history_window.undo_asked.connect(history.undo_clear)
    history_window.undo_gone.connect(history.forget_cleared)
    aloud.slowly_asked.connect(lambda on: controller.apply_setting("lookups", "read_slowly", on))
    controller.setting_changed.connect(lambda section, key, value: aloud.set_slowly(value)
                                       if (section, key) == ("lookups", "read_slowly") else None)
    controller.lookup_asked.connect(aloud.stop)  # a new lookup: whatever was being read stops
    controller.screen_lookup_asked.connect(aloud.stop)
    for shows_texts in (controller.lookup_asked, controller.screen_lookup_asked, tray.open_lookups):
        shows_texts.connect(aloud.look_for_voices)
    aloud.failed.connect(controller.message)
    controller.finished.connect(aloud.close)
    tray.open_lookups.connect(study.load)
    tray.open_lookups.connect(lambda: history_window.open(study.lookups()))
    link = LookupLink(lookups, popup, history=history)
    controller.lookup_asked.connect(link.look_up)
    screen_box = ScreenBox()
    screen_box.picked.connect(link.look_up_picture)
    screen_box.cancelled.connect(link.give_back)
    draw = partial(link.look_up_screen, screen_text.missing, controller.model_needed.emit, screen_box)
    controller.screen_lookup_asked.connect(draw)
    popup.screen_asked.connect(draw)
    tray.screen_lookup.connect(lambda: draw(MENU_GONE_MS))
    controller.finished.connect(screen_box.cancel)
    controller.finished.connect(screen_text.close)
    popup.corrected.connect(lookups.correct)
    popup.chosen.connect(lookups.choose)
    popup.language_chosen.connect(lookups.choose_language)
    popup.quiet_asked.connect(lambda: controller.apply_setting("lookups", "tell_pushed_out", False))
    pump = UiPump(ui, model, window, on_notice=controller.notice, on_lookup=link.show, on_line=controller.line)
    settings_window = SettingsWindow(settings, startup=startup, version=install.own_version())
    settings_window.changed.connect(controller.apply_setting)
    settings_window.reset_asked.connect(controller.reset)
    settings_window.restart_asked.connect(controller.restart)
    controller.setting_changed.connect(settings_window.reflect)  # the tray's changes show in an open window
    controller.running_changed.connect(settings_window.set_running)
    controller.hotkey_problem.connect(settings_window.show_hotkey_problem)
    tray.open_settings.connect(settings_window.open)
    window.all_languages_asked.connect(settings_window.open_languages)
    controller.translation_settings_asked.connect(settings_window.open_translation)
    presets = PresetActions(Presets(presets_path()), controller)
    for menu in (window.controls.presets_menu, tray.presets_menu):
        presets.shown.connect(menu.show_presets)
        menu.picked.connect(presets.pick)
        menu.back_asked.connect(presets.back)
        menu.edit_asked.connect(settings_window.open_presets)
    presets.shown.connect(settings_window.presets.show_presets)
    settings_window.presets.save_asked.connect(presets.save)
    settings_window.presets.rename_asked.connect(presets.rename)
    settings_window.update_preset_asked.connect(presets.update)
    settings_window.delete_preset_asked.connect(presets.delete)
    presets.show()
    switch_window = SwitchTranslatorWindow(settings)
    controller.offer_switch.connect(switch_window.open)
    switch_window.chosen.connect(controller.switch_translator)  # B2: only the user's click switches
    popup.switch_asked.connect(switch_window.open)  # a lookup found translation paused (B2)
    controller.finished.connect(lookups.close)
    controller.finished.connect(popup.close)
    controller.finished.connect(history_window.close)
    controller.finished.connect(switch_window.close)
    controller.message.connect(lambda text: tray.icon.showMessage(APP_NAME, text))
    controller.finished.connect(settings_window.close)  # its level meter lets go of the microphone
    download_window = ModelDownloadWindow(folder=settings["speech_models"]["folder"])
    download_window.changed.connect(controller.apply_setting)  # another folder for the speech models
    controller.setting_changed.connect(download_window.reflect)
    download_window.working.connect(lambda on: settings_window.models_folder.set_enabled(not on))  # one at a time
    settings_window.models_folder.busy.connect(download_window.hold)
    controller.model_needed.connect(download_window.ask)
    controller.running_changed.connect(download_window.set_running)
    download_window.ready.connect(controller.model_ready)
    connect_natural_voice(natural, aloud, controller, settings_window, download_window)
    download_window.declined.connect(controller.model_declined)
    controller.finished.connect(download_window.close)  # a download in progress stops; what arrived is kept
    test_window = TestMyPcWindow(settings)
    tray.test_my_pc.connect(test_window.open)
    test_window.changed.connect(controller.apply_setting)  # its advice, applied like any change in the settings
    controller.setting_changed.connect(test_window.reflect)
    controller.running_changed.connect(test_window.set_running)
    controller.finished.connect(test_window.close)  # a running test ends with the app
    controller.finished.connect(lambda: app.exit(UPDATE if controller.updating else RESTART if controller.restarting else 0))
    told = Told(user_settings_path().parent)
    reminder = ReviewReminder(settings, study, told, lambda: controller.running, controller.message.emit)
    reminder.due_changed.connect(tray.set_due)
    controller.message.connect(reminder.said)
    controller.running_changed.connect(reminder.session_changed)
    controller.finished.connect(reminder.stop)
    tray.message_clicked.connect(reminder.clicked)
    for asks in (tray.review_asked, reminder.review_asked):
        asks.connect(aloud.look_for_voices)
        asks.connect(study.load)
        asks.connect(lambda: history_window.open_review(study.lookups()))

    updates = Updates(settings, Kept(user_settings_path().parent), install.own_version(), lambda: controller.running,
                      controller.message.emit)
    update_window, page = UpdateWindow(updates.own), settings_window.updates
    controller.message.connect(updates.said)
    controller.running_changed.connect(updates.session_changed)
    controller.finished.connect(updates.close)
    controller.finished.connect(update_window.close)
    tray.message_clicked.connect(updates.clicked)

    def open_version(release) -> None:
        if release is not None:
            offer = updates.offer()
            update_window.open(release, updates.releases, offer is not None and offer.version == release.version)

    updates.open_asked.connect(open_version)
    tray.update_asked.connect(lambda: open_version(updates.offer()))
    page.version_asked.connect(open_version)
    page.check_asked.connect(updates.check_now)
    updates.listed.connect(page.show_versions)
    updates.checking.connect(page.show_checking)
    updates.check_failed.connect(page.show_problem)
    updates.offer_changed.connect(lambda release: tray.set_update(release.version if release else ""))
    update_window.install_asked.connect(updates.install)
    update_window.cancel_asked.connect(updates.cancel)
    update_window.skip_asked.connect(updates.skip)
    update_window.page_asked.connect(os.startfile)
    updates.progressed.connect(update_window.show_progress)
    updates.waiting.connect(update_window.show_waiting)
    updates.stopped.connect(update_window.show_stopped)
    updates.leave.connect(controller.update)

    def explain_hide(*changed) -> None:
        window.hide_button.setToolTip(hidden_words(settings["hotkeys"]["show_hide_window"]))

    explain_hide()
    controller.setting_changed.connect(explain_hide)  # the hotkey may be another one now
    window.hide_requested.connect(
        lambda: controller.message.emit(window.hide_button.toolTip()) if told.explain_hide() else None)
    again = OpenedAgain()
    again.asked.connect(controller.opened_again)
    listen(again.asked.emit)
    pump.start()
    controller.launch(by_windows)
    reminder.start()
    updates.start()
    if not by_windows:  # a missing speech model is asked for at the first Start then
        controller.ask_for_models()
    code = app.exec()
    pump.stop()
    return code
