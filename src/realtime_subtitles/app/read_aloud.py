"""Reading lookups aloud, as the windows see it (docs/read-aloud.md, F3).

Lives on the GUI thread, between the speaker buttons and the reader's own
threads. A text's key is (the window it is in, which text of it), so a window
that closes stops only a reading that began in it.
"""

from typing import Callable

from PySide6.QtCore import QObject, Qt, Signal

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
    _failed_there = Signal()  # from the reader's thread

    def __init__(self, own_voice: OwnVoice | None, slowly: bool, make_reader: Callable = Reader):
        super().__init__()
        self.slowly = slowly
        self._failed_there.connect(lambda: self.failed.emit(t("Could not read it aloud.")), Qt.ConnectionType.AutoConnection)
        self._reader = make_reader(own_voice, lambda key: self.reading_changed.emit(), self._failed_there.emit)
        self._reader.voices_changed = self.voices_changed.emit

    def look_for_voices(self) -> None:
        """A text is about to be shown: a voice added in Windows' settings counts at once."""
        self._reader.refresh()

    def has_voice(self, language: str) -> bool:
        return self._reader.voice_for(language) is not None

    def is_reading(self, key: Key) -> bool:
        return self._reader.key == key

    def toggle(self, key: Key, text: str, language: str) -> None:
        """A click on a text's button: read it, or stop it if it is the one being read."""
        if self.is_reading(key):
            self._reader.stop()
        else:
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
