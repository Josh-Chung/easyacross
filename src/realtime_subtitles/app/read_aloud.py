"""Reading lookups aloud, as the windows see it (docs/read-aloud.md, F3).

Lives on the GUI thread, between the speaker buttons and the reader's own
threads. A text's key is (the window it is in, which text of it), so a window
that closes stops only a reading that began in it. The natural English voice is
offered here too (docs/natural-voice.md F4): at the first reading that could
use it, once each time the app runs, until the user says yes or no.
"""

from typing import Callable

from PySide6.QtCore import QObject, Qt, Signal

from realtime_subtitles.app.natural_voice import NOT_DOWNLOADED, NaturalEnglish
from realtime_subtitles.infra.wording import t
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.speech.reader import Reader

POPUP, HISTORY = "popup", "history"  # the windows
Key = tuple  # (window, ...)


class ReadAloud(QObject):
    """One for the whole app."""

    reading_changed = Signal()
    voices_changed = Signal()
    slowly_changed = Signal(bool)
    slowly_asked = Signal(bool)  # a click on Slow: the setting to keep
    failed = Signal(str)  # words for the user
    voice_offered = Signal(str)  # the natural voice, in this window
    voice_refused = Signal()  # Don't ask again: the setting to keep
    download_asked = Signal()  # of the natural voice
    _failed_there = Signal()  # from the reader's thread

    def __init__(self, own_voice: OwnVoice | None, slowly: bool, make_reader: Callable = Reader,
                 natural: NaturalEnglish | None = None, refused: bool = False):
        super().__init__()
        self.slowly, self.refused = slowly, refused
        self._natural, self._offered = natural, False
        self._failed_there.connect(lambda: self.failed.emit(t("Could not read it aloud.")), Qt.ConnectionType.AutoConnection)
        self._reader = make_reader(own_voice, lambda key: self.reading_changed.emit(), self._failed_there.emit, natural=natural)
        self._reader.voices_changed = self.voices_changed.emit

    def look_for_voices(self) -> None:
        """A text is about to be shown: a voice added in Windows' settings counts at once."""
        self._reader.refresh()

    def can_read(self, text: str, language: str) -> bool:
        """Whether a click does something: a voice reads it, or the natural one can be had for it."""
        return self._reader.voice_for(language) is not None or self._offers(text, language) or (
            self._natural is not None and self._natural.reads(text, language))

    def _offers(self, text: str, language: str) -> bool:
        natural = self._natural
        return natural is not None and natural.on and not self.refused and natural.is_for(text, language) \
            and natural.state() == NOT_DOWNLOADED

    def natural_changed(self) -> None:
        """Downloaded, deleted, turned on or off, or refused."""
        self.voices_changed.emit()

    def is_reading(self, key: Key) -> bool:
        return self._reader.key == key

    def is_silent(self, key: Key) -> bool:
        """It is being read, and nothing is heard of it yet."""
        return self.is_reading(key) and self._reader.silent

    def coming_near(self, text: str, language: str) -> None:
        """The mouse or the keyboard has reached its button: the natural voice may load meanwhile."""
        if self._natural is not None:
            self._natural.prepare(text, language)

    def toggle(self, key: Key, text: str, language: str) -> None:
        """A click on a text's button: read it, or stop it if it is the one being read."""
        if self.is_reading(key):
            self._reader.stop()
            return
        silent = self._reader.voice_for(language) is None  # without the natural voice, nothing can read it
        if self._offers(text, language) and (silent or not self._offered):
            self._offered = True
            self.voice_offered.emit(key[0])
            if silent:
                return
        self._reader.read(key, text, language, self.slowly)

    def stop(self, window: str = "") -> None:
        """Stop a reading that began in window; "": any."""
        key = self._reader.key
        if key is not None and window in ("", key[0]):
            self._reader.stop()

    def set_slowly(self, on: bool) -> None:
        """The setting as it is now; it applies from the next reading."""
        self.slowly = on
        self.slowly_changed.emit(on)

    def close(self) -> None:
        self._reader.close()


def connect_natural_voice(natural: NaturalEnglish, aloud: ReadAloud, controller, settings_window, download_window) -> None:
    """Its setting, its download and its deletion, between the windows that show them (docs/natural-voice.md F4, F5)."""
    page = settings_window.general
    natural.in_session = lambda: controller.running

    def show() -> None:
        aloud.natural_changed()
        page.voice_state_changed(natural.state())

    def changed(section: str, key: str, value) -> None:
        if section == "speech_models":  # another folder: the voice may be there, or not
            show()
        elif (section, key) == ("lookups", "natural_voice_refused"):
            aloud.refused = value
            show()
        elif (section, key) == ("lookups", "natural_voice"):
            natural.on = value
            if not value:
                aloud.stop()
            elif aloud.refused:  # turned on by hand after a No: the offer may come again
                controller.apply_setting("lookups", "natural_voice_refused", False)
            show()

    def download() -> None:
        if (missing := natural.missing()) is not None:
            controller.model_needed.emit(missing)
        show()

    def downloaded() -> None:
        natural.downloaded()
        show()

    def delete() -> None:
        aloud.stop()
        if not natural.delete():
            controller.message.emit(t("Some of the voice's files could not be deleted."))
        show()

    controller.setting_changed.connect(changed)
    aloud.voice_refused.connect(lambda: controller.apply_setting("lookups", "natural_voice_refused", True))
    for asks in (aloud.download_asked, page.voice_download_asked):
        asks.connect(download)
    page.voice_delete_asked.connect(delete)
    download_window.ready.connect(downloaded)
    aloud.reading_changed.connect(lambda: page.voice_state_changed(natural.state()))  # it may have been found damaged, or slow
    show()
