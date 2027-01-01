"""What a session's notices and lines have the app tell the user, or ask, and the user's answer.

Lines that fall behind while two large models run bring one notice a
session (PRD F16). Where the PC is short of memory, its click changes to the
lighter way; elsewhere that would only add work, so it advises to turn one
source off. The app never changes anything by itself.

A source that detects its language and keeps to one that another model hears
better brings one question (language_offer.py, PRD F15): on the window, or as
a notice to click where the window is locked or hidden.

A session that starts without a translator, for want of a key say, is told on
the window, or as a notice to click, with the way to the settings.

When the free limit pauses translation, its notice and a tray item offer the
switch window (B2).

Nothing here changes a setting: what the user accepts goes out as a signal,
and the controller does it.
"""

from typing import Callable

from PySide6.QtCore import QObject, Signal

from realtime_subtitles.app.language_offer import LanguageOffers, Offer
from realtime_subtitles.app.two_models import heavy, needs, short_of_memory, wants_lighter
from realtime_subtitles.infra.wording import t
from realtime_subtitles.output.save_folder import SavingNotice
from realtime_subtitles.pipeline.stream_worker import FALLING_BEHIND, STOPPED, StreamNotice
from realtime_subtitles.recognition.engine import PC_AUDIO
from realtime_subtitles.translation.translator import PAUSED, RESUMED, TranslationNotice
from realtime_subtitles.ui.language_menu import language_name


class SessionNotices(QObject):
    """Lives on the GUI thread, as the controller does: a word said on the session's thread arrives there too."""

    switch_asked = Signal()  # B2: the user asked to see the paid providers
    language_accepted = Signal(str, str)  # Switch: the source and the language it sounds like
    lighter_accepted = Signal()
    microphone_asked = Signal()  # it turned itself off: the user turns it on again
    translation_settings_asked = Signal()  # a session translates nothing: the user asked to mend it

    def __init__(self, settings: dict, window, tray, say: Callable[[str], None], running: Callable[[], bool]):
        super().__init__()
        self._settings, self._window, self._tray = settings, window, tray  # the settings: the controller's own, live
        self._say, self._running = say, running
        self._paused = False  # free translation paused: the switch is on offer
        self._last_message = ""
        self._switch_message = None  # the paused notice last shown with its "click to switch" hint
        self._lighter_message = None  # this session's falling-behind notice that offers the lighter way
        self._advised = False  # this session's falling-behind notice is out
        self._no_translator_message = None  # why this session translates nothing, when it went out as a notice
        self._microphone_message = None  # that the microphone turned itself off, when it went out as a notice
        self._offers = LanguageOffers()
        self._offer: Offer | None = None  # the question last asked
        self._offer_message = None  # its words, when it went out as a notice
        window.offer_accepted.connect(self._take_offer)
        window.offer_refused.connect(lambda: self._offers.refuse(self._offer))
        window.no_translator.accepted.connect(self.translation_settings_asked)
        window.microphone_off.accepted.connect(self.microphone_asked)
        tray.message_clicked.connect(self._message_clicked)

    def new_session(self) -> None:
        self._lighter_message, self._advised, self._no_translator_message = None, False, None
        self._offers.new_session()

    def notice(self, item) -> None:
        """A notice from the session (through the Qt adapter): the ones that need words reach the user."""
        paused = isinstance(item, TranslationNotice) and item.kind == PAUSED
        if isinstance(item, TranslationNotice) and item.kind in (PAUSED, RESUMED):
            self.set_paused(paused)
        if isinstance(item, (SavingNotice, TranslationNotice)) or (isinstance(item, StreamNotice) and item.kind == STOPPED):
            if paused:  # remembered whole: a click on it, in any language, offers the switch
                self._switch_message = t("{notice} Click here to switch to a paid translator.", notice=item.message)
            self._say(self._switch_message if paused else item.message)
        if isinstance(item, StreamNotice) and item.kind == FALLING_BEHIND:
            self._advise(item)

    def no_translator(self, problem: str) -> None:
        """The session just started has no translator; one is found only at a Start."""
        if not self._running():
            return
        words = t("{problem} Only the original lines show until this is fixed and you press Stop, then Start.",
                  problem=problem)
        if self._cannot_ask():
            self._no_translator_message = t("{notice} Click here to open the settings.", notice=words)
            self._say(self._no_translator_message)
        else:
            self._window.show_no_translator(words)

    def microphone_rested(self, minutes: int) -> None:
        """It turned itself off: said once, with a click to turn it on again (docs/microphone-off-by-itself.md)."""
        words = t("The microphone turned off after {minutes} minutes without words.", minutes=minutes)
        if self._cannot_ask() or self._window.asks():
            self._microphone_message = t("{notice} Click here to turn it on.", notice=words)
            self._say(self._microphone_message)
        else:
            self._window.show_microphone_off(words)

    def withdraw_microphone(self) -> None:
        """It is on again, switched off by hand, or the session stopped."""
        self._microphone_message = None
        self._window.microphone_off.withdraw()

    def _cannot_ask(self) -> bool:
        """On the window: a click goes through it, or it is not there."""
        return self._window.locked or not self._window.isVisible()

    def _advise(self, notice: StreamNotice) -> None:
        """Two large models are too much for this PC now: said once a session; only a click changes it."""
        if not self._running() or self._advised or not heavy(self._settings) or wants_lighter(self._settings):
            return
        self._advised = True
        if short_of_memory():
            self._lighter_message = t("{notice}. This PC is short of memory. Click here to use one lighter model: it "
                                      "needs less memory, with more mistakes.", notice=notice.message)
            self._say(self._lighter_message)
        else:
            self._say(t("{notice}. Two languages at once are too much for this PC now: turning off PC audio or "
                        "the microphone helps the other keep up.", notice=notice.message))

    def line(self, line) -> None:
        """A finished line, new or with its translation (through the Qt adapter): it may bring the question whether to
        switch to the language it is in (PRD F15)."""
        if not self._running() or (offer := self._offers.line(line, asking=self._window.asks())) is None:
            return
        languages = {**self._settings["languages"], offer.source: offer.language}
        if needs({**self._settings, "languages": languages}, offer.source)[0].lighter:  # the same model would go on hearing it
            return
        sounds = t("PC audio sounds like {language}.", language=language_name(offer.language)) \
            if offer.source == PC_AUDIO else t("The microphone sounds like {language}.", language=language_name(offer.language))
        self._offer = offer
        if self._cannot_ask():
            self._offer_message = t("{sounds} Click here to switch for better accuracy.", sounds=sounds)
            self._say(self._offer_message)
        else:
            self._window.ask_offer(t("{sounds} Switch for better accuracy?", sounds=sounds))

    def _take_offer(self) -> None:
        offer, self._offer, self._offer_message = self._offer, None, None
        self.language_accepted.emit(offer.source, offer.language)

    def withdraw_offer(self, source: str = "") -> None:
        """The question no longer holds: this source changed, or, with none named, the session stopped."""
        if source:
            self._offers.forget(source)
        if self._offer and source in ("", self._offer.source):
            self._offer = self._offer_message = None
            self._window.offer.withdraw()

    def set_paused(self, paused: bool) -> None:
        self._paused = paused
        self._tray.set_paused(paused)

    def said(self, text: str) -> None:
        self._last_message = text

    def _message_clicked(self) -> None:
        if self._paused and self._last_message == self._switch_message:
            self.switch_asked.emit()
        elif self._last_message and self._last_message == self._no_translator_message:
            self.translation_settings_asked.emit()
        elif self._last_message and self._last_message == self._microphone_message:
            self.microphone_asked.emit()
        elif self._running() and self._last_message == self._lighter_message:
            self.lighter_accepted.emit()
        elif self._running() and self._offer and self._last_message == self._offer_message:
            self._take_offer()
