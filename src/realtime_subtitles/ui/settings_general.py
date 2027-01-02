"""The settings window's General page: the interface language (issue #5), the global hotkeys (DI4), reading a
selection by copying (issue #7), the reminder of cards to review, and what happens at the start: a session (SE1),
and the app itself with Windows (docs/review-reminder.md F4).

A language is saved at once and shows from the next start: while the chosen
one differs from the language shown now, the page says so beside Restart
now. Each language is named in its own script, so every reader finds theirs.

A hotkey is recorded by pressing it. The controller tries it at once: taken,
it is saved; refused, the old combination is taken back, and the reason
shows beside the field, which goes back to the combination that works.
"""

from functools import partial

from PySide6.QtCore import QLocale, QTime, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QCheckBox, QComboBox, QKeySequenceEdit, QPushButton

from realtime_subtitles.app.natural_voice import NOT_DOWNLOADED, READY, TOO_SLOW
from realtime_subtitles.infra import display_language, wording
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui.hotkeys import from_qt, to_qt
from realtime_subtitles.ui.natural_voice_offer import voice_size
from realtime_subtitles.ui.reset_question import ResetQuestion
from realtime_subtitles.ui.settings_parts import HelpText, HotkeyField, Page, WarningText


def _tell_keys(edit: QKeySequenceEdit, label: str, *changed) -> None:
    """The field's name with its keys: a screen reader would read only the name."""
    edit.setAccessibleName(t("{action}. Hotkey: {keys}", action=label, keys=edit.keySequence().toString() or t("none")))


OWN_NAMES = {wording.ENGLISH: "English", wording.SIMPLIFIED: "简体中文", wording.TRADITIONAL: "繁體中文"}


class GeneralPage(Page):
    voice_download_asked = Signal()  # of the natural English voice
    voice_delete_asked = Signal()  # and the question answered yes
    restart_asked = Signal()  # Restart now: the app quits, then opens again in the chosen language

    @property
    def title(self) -> str:
        return t("General")

    def __init__(self, settings: dict, startup=None):
        """startup: an infra.windows_startup.WindowsStartup; without one, or from the source code, its switch is gray."""
        super().__init__()
        self._startup, self._starts = startup, dict(settings["startup"])
        self._language = settings["interface"]["language"]
        self._hotkeys = dict(settings["hotkeys"])
        self._session = dict(settings["session"])
        self._lookups = dict(settings["lookups"])
        self.hotkey_edits: dict[str, QKeySequenceEdit] = {}
        self.hotkey_warnings: dict[str, WarningText] = {}
        self._hotkey_labels: dict[str, str] = {}

        self.group(t("Language"))
        self.language_box = QComboBox()
        self.language_box.addItem(t("Follow Windows"), display_language.FOLLOW_WINDOWS)
        for language, name in OWN_NAMES.items():
            self.language_box.addItem(name, language)
        self.row(t("Interface language"), self.language_box)
        self.language_note = HelpText()
        self.full_row(self.language_note)
        self.restart_button = QPushButton(t("Restart now"))
        self.restart_row = self._side_by_side([self.restart_button])
        self.full_row(self.restart_row)

        self.group(t("Hotkeys"))
        hotkeys = {"start_stop_session": t("Start or stop a session"), "show_hide_window": t("Show or hide the window"),
                   "toggle_microphone": t("Turn the microphone on or off"), "lookup": t("Look up the selection"),
                   "screen_lookup": t("Look up from the screen")}
        purposes = {"start_stop_session": t("Starts the subtitles, or stops them"),
                    "show_hide_window": t("Shows the subtitle window, or hides it"),
                    "toggle_microphone": t("During a session: subtitles for what you say, on or off"),
                    "lookup": t("Select a word or a sentence in any program, then press this: a small window shows its translation."),
                    "screen_lookup": t("Press this, then draw a box around text in a picture or a video: a small window shows its translation.")}
        # Narrator reads only the name of such a field (Josh, 2027-01-01), so it says what a lookup is
        spoken = {"lookup": t("Look up the selection: translate the text you selected"),
                  "screen_lookup": t("Look up from the screen: translate text in a picture or a video")}
        for name, label in hotkeys.items():
            edit = HotkeyField()
            self.purpose(edit, purposes[name])
            edit.setMaximumSequenceLength(1)
            self.hotkey_edits[name] = edit
            self.row(label, edit)
            self._hotkey_labels[name] = spoken.get(name, label)
            edit.keySequenceChanged.connect(partial(_tell_keys, edit, self._hotkey_labels[name]))
            self.hotkey_warnings[name] = WarningText()
            self.full_row(self.hotkey_warnings[name])
        how = HelpText(t("Click a field and press the keys: Ctrl, Alt or Win with a letter, a digit or F1 to F24."))
        self.full_row(how)  # explains the last field
        for edit in list(self.hotkey_edits.values())[:-1]:
            self.explain(edit, how)

        self.group(t("Selection translation"))
        self.copy_box = QComboBox()
        for label, choice in ((t("Ask first"), "ask"), (t("Yes"), "yes"), (t("No"), "no")):
            self.copy_box.addItem(label, choice)
        self.purpose(self.copy_box, t("Some programs do not share the text you select. A lookup can then copy it to read it."))
        self.row(t("Read it by copying when a program cannot share its selection"), self.copy_box)
        self.full_row(HelpText(t("The text is on the clipboard for a moment, where programs that watch the clipboard "
                                 "can see it; then your clipboard is put back and the copy removed from clipboard "
                                 "history. Never in a terminal.")))
        self.tell_pushed_out_box = QCheckBox(t("Tell me when a copy pushes out a clipboard history entry"))
        self.purpose(self.tell_pushed_out_box, t("When clipboard history is full, a lookup that copies pushes out its oldest entry."))
        self.full_row(self.tell_pushed_out_box)
        self.read_slowly_box = QCheckBox(t("Read aloud slowly"))
        self.purpose(self.read_slowly_box, t("For the button that reads a lookup aloud"))
        self.full_row(self.read_slowly_box)
        self.natural_voice_box = QCheckBox(t("Natural English voice"))
        self.purpose(self.natural_voice_box, t("Reads an English lookup aloud; other languages keep Windows' voice."))
        self.full_row(self.natural_voice_box)
        self.full_row(HelpText(t("It sounds more like a person. It is downloaded once ({size}), runs on this PC, and uses "
                                 "about 600 MB of memory while it reads and for ten minutes after.", size=voice_size())))
        self.voice_state = HelpText(live=True)
        self.full_row(self.voice_state)
        self.voice_download_button, self.voice_delete_button = QPushButton(t("Download voice...")), QPushButton(t("Delete voice..."))
        self.purpose(self.voice_download_button, t("Opens the download of the natural English voice"))
        self.purpose(self.voice_delete_button, t("Takes the natural voice off this PC, after asking"))
        self.full_row(self._side_by_side([self.voice_download_button, self.voice_delete_button]))
        self.voice_state_changed(NOT_DOWNLOADED)

        self.group(t("Review"))
        self.remind_box = QCheckBox(t("Remind me when cards are due"))
        self.full_row(self.remind_box)
        self.hour_box = QComboBox()
        for hour in range(24):  # in English as this PC writes its time; in Chinese on 24 hours, never with its AM or PM
            self.hour_box.addItem(QLocale.system().toString(QTime(hour, 0), QLocale.FormatType.ShortFormat)
                                  if wording.language() == wording.ENGLISH else f"{hour}:00", hour)
        self.row(t("Time"), self.hour_box)
        self.remind_note = HelpText()
        self.full_row(self.remind_note)

        self.group(t("Start-up"))
        self.with_windows_box = QCheckBox(t("Start EasyAcross when Windows starts"))
        self.with_windows_box.setEnabled(startup is not None and startup.possible)
        self.full_row(self.with_windows_box)
        self.full_row(HelpText(t("Only the tray icon appears, and no session starts by itself.")))
        self.windows_off_note = WarningText()
        self.full_row(self.windows_off_note)
        self.windows_list_button = QPushButton(t("Open Windows' startup apps"))
        self.windows_list_row = self._side_by_side([self.windows_list_button])
        self.full_row(self.windows_list_row)
        self.start_at_launch_box = QCheckBox(t("Start a session when the app opens"))
        self.full_row(self.start_at_launch_box)
        self.full_row(HelpText(t("Otherwise the app opens stopped, holding no microphone or speakers, until you press Start.")))

        self.resets = {
            ("interface", "language"): (t("Interface language"), self.language_box),
            **{("hotkeys", name): (label, str) for name, label in hotkeys.items()},
            ("lookups", "copy_to_read"): (t("Read it by copying when a program cannot share its selection"), self.copy_box),
            ("lookups", "tell_pushed_out"): (self.tell_pushed_out_box.text(), self.tell_pushed_out_box),
            ("lookups", "read_slowly"): (self.read_slowly_box.text(), self.read_slowly_box),
            ("lookups", "natural_voice"): (self.natural_voice_box.text(), self.natural_voice_box),
            ("lookups", "remind"): (self.remind_box.text(), self.remind_box),
            ("lookups", "remind_hour"): (t("Time"), self.hour_box),
            ("startup", "with_windows"): (self.with_windows_box.text(), self.with_windows_box),
            ("session", "start_at_launch"): (self.start_at_launch_box.text(), self.start_at_launch_box)}
        self._show()
        self.language_box.currentIndexChanged.connect(self._language_chosen)
        self.restart_button.clicked.connect(self.restart_asked)
        for name, edit in self.hotkey_edits.items():
            edit.keySequenceChanged.connect(lambda sequence, name=name: self._recorded(name, sequence))
            edit.editingFinished.connect(self._show)  # an emptied field shows the working combination again
        self.start_at_launch_box.toggled.connect(self._start_at_launch)
        self.copy_box.currentIndexChanged.connect(
            lambda: self._lookup_setting("copy_to_read", self.copy_box.currentData()))
        self.tell_pushed_out_box.toggled.connect(lambda on: self._lookup_setting("tell_pushed_out", on))
        self.read_slowly_box.toggled.connect(lambda on: self._lookup_setting("read_slowly", on))
        self.natural_voice_box.toggled.connect(lambda on: self._lookup_setting("natural_voice", on))
        self.voice_download_button.clicked.connect(self.voice_download_asked)
        self.voice_delete_button.clicked.connect(self._ask_to_delete_voice)
        self.remind_box.toggled.connect(lambda on: self._lookup_setting("remind", on))
        self.hour_box.currentIndexChanged.connect(lambda: self._lookup_setting("remind_hour", self.hour_box.currentData()))
        self.with_windows_box.toggled.connect(self._start_with_windows)
        if startup is not None:
            self.windows_list_button.clicked.connect(startup.open_windows_list)

    def voice_state_changed(self, state: str) -> None:
        """Whether the natural voice is on this PC, and whether it rests."""
        self.voice_state.say({NOT_DOWNLOADED: t("Not downloaded: Windows' voice reads."), READY: t("Downloaded."),
                              TOO_SLOW: t("This PC could not keep up with it just now, so Windows' voice reads for the "
                                          "next ten minutes.")}[state])
        self.voice_download_button.setHidden(state != NOT_DOWNLOADED)
        self.voice_delete_button.setHidden(state == NOT_DOWNLOADED)

    def _ask_to_delete_voice(self) -> None:
        question = ResetQuestion(t("Delete the natural English voice?"), [], [
            t("Its files leave this PC ({size}), and Windows' voice reads English again. You can download it again at any "
              "time.", size=voice_size())], self.window(), yes=t("Delete"))
        question.accepted.connect(self.voice_delete_asked)
        question.open()

    def _language_chosen(self) -> None:
        self._language = self.language_box.currentData()
        self.changed.emit("interface", "language", self._language)
        self._show()

    def _recorded(self, name: str, sequence: QKeySequence) -> None:
        if sequence.isEmpty():
            return
        text = from_qt(sequence.toString(QKeySequence.SequenceFormat.PortableText))
        if text != self._hotkeys[name]:
            self.changed.emit("hotkeys", name, text)

    def _start_at_launch(self, on: bool) -> None:
        self._session["start_at_launch"] = on
        self.changed.emit("session", "start_at_launch", on)

    def _start_with_windows(self, on: bool) -> None:
        self._starts["with_windows"] = on
        self.changed.emit("startup", "with_windows", on)
        self._show()

    def _lookup_setting(self, key: str, value) -> None:
        self._lookups[key] = value
        self.changed.emit("lookups", key, value)
        self._show()

    def showEvent(self, event) -> None:
        """What Windows has now: its list of startup apps may have been changed there."""
        super().showEvent(event)
        if self._startup is not None and self._startup.possible:
            self._starts["with_windows"] = self._startup.on()
        self._show()

    def show_hotkey_problem(self, name: str, text: str) -> None:
        """Why a combination was refused, beside its field; empty once one is taken."""
        if name in self.hotkey_warnings:
            self.hotkey_warnings[name].say([text] if text else [])
            self._show()

    def reflect(self, section: str, key: str, value) -> None:
        if section == "hotkeys" and key in self._hotkeys:
            self._hotkeys[key] = value
        elif section == "session" and key in self._session:
            self._session[key] = value
        elif section == "lookups" and key in self._lookups:
            self._lookups[key] = value
        elif section == "startup" and key in self._starts:
            self._starts[key] = value
        elif (section, key) == ("interface", "language"):
            self._language = value
        else:
            return
        self._show()

    def _show(self) -> None:
        """Every field shows its saved value, without saying anything back; the hotkeys, the combination that works."""
        self.language_box.blockSignals(True)
        self.language_box.setCurrentIndex(self.language_box.findData(self._language))
        self.language_box.blockSignals(False)
        chosen = display_language.pick_language(self._language, display_language.windows_display_language())
        waits = chosen != wording.language()
        self.language_note.say(t("The app shows the new language the next time it starts.") if waits else "")
        self.restart_row.setHidden(not waits)
        for name, edit in self.hotkey_edits.items():
            edit.blockSignals(True)
            edit.setKeySequence(QKeySequence(to_qt(self._hotkeys[name])))
            _tell_keys(edit, self._hotkey_labels[name])
            edit.blockSignals(False)
        self.start_at_launch_box.blockSignals(True)
        self.start_at_launch_box.setChecked(bool(self._session["start_at_launch"]))
        self.start_at_launch_box.blockSignals(False)
        self.copy_box.blockSignals(True)
        self.copy_box.setCurrentIndex(self.copy_box.findData(self._lookups["copy_to_read"]))
        self.copy_box.blockSignals(False)
        self.tell_pushed_out_box.blockSignals(True)
        self.tell_pushed_out_box.setChecked(bool(self._lookups["tell_pushed_out"]))
        self.tell_pushed_out_box.blockSignals(False)
        self.read_slowly_box.blockSignals(True)
        self.read_slowly_box.setChecked(bool(self._lookups["read_slowly"]))
        self.read_slowly_box.blockSignals(False)
        for box, on in ((self.remind_box, self._lookups["remind"]), (self.natural_voice_box, self._lookups["natural_voice"]),
                        (self.with_windows_box, self._starts["with_windows"])):
            box.blockSignals(True)
            box.setChecked(bool(on))
            box.blockSignals(False)
        self.hour_box.blockSignals(True)
        self.hour_box.setCurrentIndex(self.hour_box.findData(self._lookups["remind_hour"]))
        self.hour_box.blockSignals(False)
        self.hour_box.setEnabled(bool(self._lookups["remind"]))
        self.remind_note.say(t("One notice a day at most, at this time or soon after the app starts. It says how many cards, "
                               "never their text.") + ("" if self._lookups["save"] else " " + t(
                                   "Cards need Save lookups, which is off.")))
        blocked = self._startup is not None and self._startup.turned_off_in_windows()
        self.windows_off_note.say([t("Turned off in Windows' startup apps, so it does not start.")] if blocked else [])
        self.windows_list_row.setHidden(not blocked)
