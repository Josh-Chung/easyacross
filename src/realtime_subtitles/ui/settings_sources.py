"""The settings window's Sources page: the two sources, the microphone and its input channel, and the echo options.

A source switched here acts as it does from the tray (DI4). The microphone
is chosen by name, never by number (CA1); a chosen one that is unplugged
stays chosen and says so, never swapped for another (CA5). The input channel
is offered for a multi-channel device only (CA2). The device list is read
when the page is first shown and on Refresh -- never at launch (SE1).
The device, the channel and the recognition options (the threads among
them, Settings Contract row 18) are read at Start, so a
change made during a session says it applies from the next session -- all
but one sentence per line, which a running session takes at the end of the
line in progress (Settings Contract row 17), the time after which the
microphone turns itself off, and hold to talk.
The level meter reads the chosen microphone while the page shows and no
session runs (ui/level_meter.py says why), so the gain knob can be set (CA2).
"""

from typing import Callable

from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton

from realtime_subtitles.app.quiet_microphone import MINUTES, NEVER
from realtime_subtitles.audio.convert import BOTH, INPUT_1, INPUT_2
from realtime_subtitles.audio.devices import INPUT, AudioDevice, find_device, list_wasapi_devices
from realtime_subtitles.infra.key_state import KEYS
from realtime_subtitles.infra.wording import t
from realtime_subtitles.pipeline.hold_to_talk import key_label
from realtime_subtitles.recognition.engine import MICROPHONE, PC_AUDIO
from realtime_subtitles.ui.level_meter import LevelBar, MicLevel, hints
from realtime_subtitles.ui.settings_parts import Choice, HelpText, NoticeText, Page, WarningText, measure

OPTIONS = (("microphone", "device"), ("microphone", "input_channel"),
           ("echo_guard", "mute_microphone_while_pc_plays"), ("cleanup", "repeats_and_fillers"), ("recognition", "threads"))


class SourcesPage(Page):
    @property
    def title(self) -> str:
        return t("Sources")

    def __init__(self, settings: dict, list_devices: Callable[[], list[AudioDevice]] = list_wasapi_devices, meter=None):
        super().__init__()
        self._values = {section: dict(settings[section]) for section in ("sources", "microphone", "hold_to_talk", "echo_guard", "cleanup", "lines",
                                                                       "recognition")}
        self._list_devices = list_devices
        self._devices: list[AudioDevice] | None = None  # None until the page is first shown
        self._running = False
        self._started: tuple = ()
        self.meter = meter if meter is not None else MicLevel()

        self.group(t("Sources"))
        sources = {PC_AUDIO: t("PC audio: everything the PC plays"), MICROPHONE: t("Microphone")}
        self.source_boxes = {source: QCheckBox(label) for source, label in sources.items()}
        for box in self.source_boxes.values():
            self.full_row(box)
        self.full_row(HelpText(t("Either source can be switched off or on during a session; the other keeps running.")))

        self.group(t("Microphone"))
        self.device_box, self.refresh_button = Choice(), QPushButton(t("Refresh"))
        self.purpose(self.device_box, t("The microphone that the app listens to"))
        self.purpose(self.refresh_button, t("Look for microphones again"))
        self.row(t("Device"), self.device_box, self.refresh_button)
        self.device_problem = WarningText()
        self.full_row(self.device_problem)
        self.channel_box = Choice()
        for channel, label in {INPUT_1: t("Input 1"), INPUT_2: t("Input 2"), BOTH: t("Both, mixed")}.items():
            self.channel_box.addItem(label, channel)
        self.purpose(self.channel_box, t("Which socket of the microphone's device to listen to"))
        self.row(t("Input"), self.channel_box)
        self.full_row(HelpText(t("On an audio interface, pick the input your microphone is plugged into: mixing both "
                                 "halves the voice and adds the other input's noise.")))
        self.level_bar, self.level_hint = LevelBar(), QLabel(t("Speak to see your level."))
        self.level_hint.setFixedWidth(measure())  # its own line: the longest hint never runs off the edge
        self.row(t("Level"), self.level_bar)
        self.full_row(self.level_hint)
        self.meter_problem, self.meter_note = WarningText(), HelpText()
        self.full_row(self.meter_problem)
        self.full_row(self.meter_note)
        self.device_note = NoticeText()
        self.full_row(self.device_note)
        self.headphones_note = HelpText(t("With speakers, the microphone hears the PC audio again, so a line can show "
                                          "twice. The tool drops most such echoes; headphones avoid them."))
        self.full_row(self.headphones_note)
        self.hold_box = QCheckBox(t("Hold to talk"))
        self.purpose(self.hold_box, t("While the microphone is off, it hears you as long as you hold a key"))
        self.full_row(self.hold_box)
        self.talk_key_box = Choice()
        for key in KEYS:
            self.talk_key_box.addItem(key_label(key), key)
        self.purpose(self.talk_key_box, t("The key to hold while you talk"))
        self.row(t("Key to hold"), self.talk_key_box)
        self.full_row(HelpText(t("While the microphone is off, hold the key to be heard. While it is on, the key does "
                                 "nothing. To catch your first word, the microphone stays open during a session, so "
                                 "Windows shows it as in use; what it hears while the key is up is dropped at once. "
                                 "In a program run as administrator, such as Task Manager, Windows hides the key: "
                                 "turn the microphone on with its hotkey there.")))
        self.off_after_box = Choice()
        self.off_after_box.addItem(t("Never"), NEVER)
        for minutes in MINUTES:
            self.off_after_box.addItem(t("After {minutes} minutes", minutes=minutes), minutes)
        self.purpose(self.off_after_box, t("Turns the microphone off after a time without words"))
        self.row(t("Turn off by itself"), self.off_after_box)
        self.full_row(HelpText(t("When the microphone hears no words for this long, it turns off until you turn it on "
                                 "again or start a new session. What you say while it is off is not shown or saved. "
                                 "Other people's words keep it on too.")))

        self.group(t("Recognition"))
        self.one_sentence_box = QCheckBox(t("One sentence per line"))
        self.full_row(self.one_sentence_box)
        self.one_sentence_note = HelpText(t("Each line holds one sentence, and a long one is cut at a comma, so its "
                                            "translation comes sooner. Better off for music: song lyrics get cut "
                                            "mid-phrase. A change applies at the end of the line in progress."))
        self.full_row(self.one_sentence_note)
        self.mute_box = QCheckBox(t("Mute the microphone while PC audio plays"))
        self.full_row(self.mute_box)
        self.full_row(HelpText(t("Off by default: it would also hide you talking over a video.")))
        self.cleanup_box = QCheckBox(t("Remove stumbled repeats and filler sounds"))
        self.full_row(self.cleanup_box)
        self.full_row(HelpText(t("From both sources, before a line is shown, translated or saved.")))
        self.threads_box = Choice()
        for threads, label in {2: t("2 (the default)"), 1: t("1, for a slower PC")}.items():
            self.threads_box.addItem(label, threads)
        self.row(t("Threads"), self.threads_box)
        self.threads_note = HelpText(t("The processor threads speech recognition uses, shared by both sources. "
                                       "Test my PC finds out whether this PC needs 1."))
        self.full_row(self.threads_note)
        self.options_note = NoticeText()
        self.full_row(self.options_note)

        self.resets = {
            ("sources", PC_AUDIO): (t("PC audio"), self.source_boxes[PC_AUDIO]),
            ("sources", MICROPHONE): (t("Microphone"), self.source_boxes[MICROPHONE]),
            ("microphone", "device"): (t("Device"), lambda device: device or t("Windows default")),
            ("microphone", "input_channel"): (t("Input"), self.channel_box),
            ("hold_to_talk", "enabled"): (self.hold_box.text(), self.hold_box),
            ("hold_to_talk", "key"): (t("Key to hold"), self.talk_key_box),
            ("microphone", "off_after_minutes"): (t("Turn off by itself"), self.off_after_box),
            ("lines", "one_sentence_per_line"): (self.one_sentence_box.text(), self.one_sentence_box),
            ("echo_guard", "mute_microphone_while_pc_plays"): (self.mute_box.text(), self.mute_box),
            ("cleanup", "repeats_and_fillers"): (self.cleanup_box.text(), self.cleanup_box),
            ("recognition", "threads"): (t("Threads"), self.threads_box)}
        self._show()
        for source, box in self.source_boxes.items():
            box.toggled.connect(lambda on, source=source: self._set("sources", source, on))
        self.device_box.currentIndexChanged.connect(lambda index: self._set("microphone", "device", self.device_box.itemData(index)))
        self.channel_box.currentIndexChanged.connect(
            lambda index: self._set("microphone", "input_channel", self.channel_box.itemData(index)))
        self.hold_box.toggled.connect(lambda on: self._set("hold_to_talk", "enabled", on))
        self.talk_key_box.currentIndexChanged.connect(
            lambda index: self._set("hold_to_talk", "key", self.talk_key_box.itemData(index)))
        self.off_after_box.currentIndexChanged.connect(
            lambda index: self._set("microphone", "off_after_minutes", self.off_after_box.itemData(index)))
        self.refresh_button.clicked.connect(self.refresh_devices)
        self.mute_box.toggled.connect(lambda on: self._set("echo_guard", "mute_microphone_while_pc_plays", on))
        self.cleanup_box.toggled.connect(lambda on: self._set("cleanup", "repeats_and_fillers", on))
        self.one_sentence_box.toggled.connect(lambda on: self._set("lines", "one_sentence_per_line", on))
        self.threads_box.currentIndexChanged.connect(
            lambda index: self._set("recognition", "threads", self.threads_box.itemData(index)))
        self.meter.reading.connect(self._reading)
        self.meter.problem.connect(lambda text: self.meter_problem.say([text]))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._devices is None:
            self.refresh_devices()
        self._run_meter()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.meter.stop()

    def _run_meter(self) -> None:
        """Read the chosen microphone while the page shows and no session runs; otherwise let it go."""
        if self.isVisible() and not self._running:
            self.meter_problem.say([])
            self.meter.start(self._values["microphone"]["device"], self._values["microphone"]["input_channel"])
        else:
            self.meter.stop()

    def _reading(self, level: float, hint: str) -> None:
        self.level_bar.set_level(level)
        self.level_hint.setText(hints()[hint])

    def refresh_devices(self) -> None:
        """Ask Windows for the devices now; a failure is said, and the saved choice stays."""
        try:
            self._devices = list(self._list_devices())
            self.device_problem.say([])
        except Exception as error:  # the audio system can refuse in many ways; the page must still open
            self._devices = []
            self.device_problem.say([t("The device list could not be read: {error}", error=error)])
        self._show()

    def _set(self, section: str, key: str, value) -> None:
        self._values[section][key] = value
        self._show()
        if section == "microphone":
            self._run_meter()
        self.changed.emit(section, key, value)

    def reflect(self, section: str, key: str, value) -> None:
        if section in self._values:
            moved = self._values[section].get(key) != value
            self._values[section][key] = value
            self._show()
            if moved and section == "microphone":
                self._run_meter()

    def set_running(self, running: bool) -> None:
        self._running = running
        self._started = self._options()
        self._show()
        self.meter_note.say(t("The level meter rests during a session and returns when it stops.") if running else "")
        self._run_meter()

    def _options(self) -> tuple:
        return tuple(self._values[section][key] for section, key in OPTIONS)

    def _show(self) -> None:
        """Every control shows the settings as they are now, without saying anything back."""
        controls = (*self.source_boxes.values(), self.device_box, self.channel_box, self.hold_box, self.talk_key_box,
                    self.off_after_box, self.mute_box, self.cleanup_box,
                    self.one_sentence_box, self.threads_box)
        for control in controls:
            control.blockSignals(True)
        for source, box in self.source_boxes.items():
            box.setChecked(bool(self._values["sources"][source]))
        chosen = self._values["microphone"]["device"]
        self._fill_devices(chosen)
        self.channel_box.setCurrentIndex(max(0, self.channel_box.findData(self._values["microphone"]["input_channel"])))
        self.hold_box.setChecked(bool(self._values["hold_to_talk"]["enabled"]))
        self.talk_key_box.setCurrentIndex(max(0, self.talk_key_box.findData(self._values["hold_to_talk"]["key"])))
        self.off_after_box.setCurrentIndex(max(0, self.off_after_box.findData(self._values["microphone"]["off_after_minutes"])))
        device = find_device(self._devices, INPUT, chosen) if self._devices else None
        self.channel_box.setEnabled(device is None or device.channels > 1)
        self.mute_box.setChecked(bool(self._values["echo_guard"]["mute_microphone_while_pc_plays"]))
        self.cleanup_box.setChecked(bool(self._values["cleanup"]["repeats_and_fillers"]))
        self.one_sentence_box.setChecked(bool(self._values["lines"]["one_sentence_per_line"]))
        self.threads_box.setCurrentIndex(max(0, self.threads_box.findData(self._values["recognition"]["threads"])))
        for control in controls:
            control.blockSignals(False)
        now, started = self._options(), self._started
        waits = t("This applies from the next session: the running session keeps what it opened with.")
        self.device_note.say([waits] if self._running and now[:2] != started[:2] else [])
        self.options_note.say([waits] if self._running and now[2:] != started[2:] else [])

    def _fill_devices(self, chosen: str) -> None:
        inputs = [device for device in self._devices or [] if device.kind == INPUT]
        default = next((device for device in inputs if device.is_default), None)
        self.device_box.clear()
        self.device_box.addItem(t("Windows default: {device}", device=default.display_name) if default
                                else t("Windows default"), "")
        for device in inputs:
            self.device_box.addItem(device.display_name, device.display_name)
        if chosen and self.device_box.findData(chosen) < 0:
            self.device_box.addItem(t("{device} (not connected)", device=chosen) if self._devices is not None else chosen,
                                    chosen)
        self.device_box.setCurrentIndex(self.device_box.findData(chosen))
