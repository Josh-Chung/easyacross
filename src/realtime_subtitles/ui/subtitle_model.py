"""What the subtitle window shows: pairs, partials and status marks (DI3, H5).

Every item the session puts on the UI queue lands here, on the GUI thread.
A pair is a final's original line with what goes beneath it: its
translation, "..." while the translation is out, or the "not translated"
mark (TR8). Each source's sentence still being spoken shows as a partial row
at the bottom, until its final takes its place, or until the sentence closes
without a line -- an echo the guard dropped (CA6), a stream that stopped.
While a source's speech model loads, its partial row says so, where its words
will appear (issue #2).
Rows count toward the visible pairs (three by default), oldest first; each
final row knows its age, so older pairs can fade (G3).

A session's beginning and end arrive on the queue in order with its lines:
the beginning empties the window, the end keeps the lines and takes the
session's marks away. Status marks follow what the current session does,
never a switch alone:
recording, saving, a stream in trouble or stopped, translation paused or its
key rejected. Each mark has a text label, so no state is carried by color
alone (H5). Qt-free, so the rules are plain tests.
"""

from dataclasses import dataclass

from realtime_subtitles.infra.wording import t
from realtime_subtitles.output.save_folder import SAVING_STOPPED, SavingNotice
from realtime_subtitles.pipeline.coordinator import NOT_NEEDED, NOT_TRANSLATED, PENDING, Line, SentenceClosed
from realtime_subtitles.pipeline.hold_to_talk import HEARD, OPEN, WAITING
from realtime_subtitles.pipeline.session import SavingEnded, SessionStarted, SessionStopped, SourceSwitched
from realtime_subtitles.pipeline.stream_worker import CAUGHT_UP, LISTENING, LOADING, READY, STOPPED, StreamNotice
from realtime_subtitles.recognition.engine import MICROPHONE, PARTIAL, PC_AUDIO, RecognitionEvent
from realtime_subtitles.translation.translator import KEY_REJECTED, PAUSED, RESUMED, TranslationNotice

FINAL_ROW, PARTIAL_ROW = "final", "partial"
PENDING_TEXT = "..."  # a translation not yet back (DI3)
TRANSLATED_STATE, PENDING_STATE, NONE_STATE = "translated", "pending", "none"

# mark kinds, each drawn with its own icon beside its label
RECORDING, SAVING = "recording", "saving"
STREAM_TROUBLE, STREAM_STOPPED = "stream_trouble", "stream_stopped"
TRANSLATION_PAUSED, KEY_REJECTED_MARK = "translation_paused", "key_rejected"
HEARING_YOU = "hearing_you"  # the microphone is off, and its key is held (docs/hold-to-talk.md)
SOURCE_OFF = "source_off"  # a source the user switched off (issue #1), not a failure
_KEEP_FINALS = 32  # more than any window shows


@dataclass(frozen=True)
class Row:
    """One row as shown: a pair, or a sentence still being spoken."""

    source: str
    original: str
    translation: str  # what goes beneath: the translation, "...", the mark, or "" for a partial
    kind: str  # FINAL_ROW or PARTIAL_ROW
    translation_state: str  # TRANSLATED_STATE, PENDING_STATE, NOT_TRANSLATED or NONE_STATE
    age: int  # 0 for the newest final, 1 for the one before; 0 for a partial
    key: tuple = ()  # the same while the row is shown, so the window can glide it to a new place (issue #6)


@dataclass(frozen=True)
class Mark:
    """A status mark: its kind picks the icon; its label says it in words (H5)."""

    kind: str
    label: str


def _final_row(line: Line, age: int) -> Row:
    if line.status == PENDING:
        beneath, state = PENDING_TEXT, PENDING_STATE
    elif line.status == NOT_TRANSLATED:
        beneath, state = t("(not translated)"), NOT_TRANSLATED  # the saved files keep theirs in English (TF3)
    elif line.status == NOT_NEEDED:
        beneath, state = "", NONE_STATE
    else:
        beneath, state = line.translation, TRANSLATED_STATE
    return Row(line.final.source, line.final.text, beneath, FINAL_ROW, state, age, (FINAL_ROW, line.number))


class SubtitleModel:
    """Used from the GUI thread only."""

    def __init__(self, pairs: int = 3):
        self.pairs = pairs
        self._finals: dict[int, Line] = {}  # by line number, in the order they appeared
        self._partials: dict[str, RecognitionEvent] = {}  # by source, in the order they appeared
        self._loading: dict[str, str] = {}  # by source, the words shown while its speech model loads
        self._streams: dict[str, StreamNotice] = {}  # a stream's latest notice, while it is not simply listening
        self._translation: TranslationNotice | None = None
        self._recording = self._saving = False
        self._listening: set[str] | None = None  # the sources listening while a session runs; None while stopped
        self._open: set[str] = set()  # the sources whose device is open: what is said there will show
        self._talk: StreamNotice | None = None  # a microphone that is off but ready: its key is up, or down
        self._waits = ""  # its words while its key was last up
        self._newest: dict[str, int] = {}  # by source, its newest line's number

    def handle(self, item) -> None:
        """One item from the UI queue."""
        if isinstance(item, Line):
            if item.number not in self._finals:  # its final; a translation comes back as the same line (issue #6)
                self._partials.pop(item.final.source, None)
                self._newest[item.final.source] = item.number
            self._finals[item.number] = item
            while len(self._finals) > _KEEP_FINALS:
                del self._finals[next(iter(self._finals))]
        elif isinstance(item, RecognitionEvent) and item.kind == PARTIAL:
            self._partials.pop(item.source, None)  # moves to the end: the newest
            self._partials[item.source] = item
        elif isinstance(item, SentenceClosed):
            self._partials.pop(item.source, None)
        elif isinstance(item, StreamNotice):
            self._stream_notice(item)
        elif isinstance(item, TranslationNotice):
            if item.kind in (PAUSED, KEY_REJECTED):
                self._translation = item
            elif item.kind == RESUMED:
                self._translation = None
        elif isinstance(item, SavingNotice) and item.kind == SAVING_STOPPED:  # that file stopped by itself
            if item.name == "audio":
                self._recording = False
            elif item.name == "transcript":  # the lookups file is no session's: its marks stay
                self._saving = False
        elif isinstance(item, SessionStarted):  # in the queue's order, so no line of the last session is lost
            self.reset()
            self.set_saving(transcript="transcript" in item.saving, audio="audio" in item.saving)
            self._listening = set(item.sources)
        elif isinstance(item, SourceSwitched) and self._listening is not None:
            (self._listening.add if item.on else self._listening.discard)(item.source)
            if not item.on:
                self._loading.pop(item.source, None)
                self._open.discard(item.source)
                if item.source == MICROPHONE:
                    self._talk = None
        elif isinstance(item, SavingEnded):  # switched off mid-session: that file is closed
            if item.name == "audio":
                self._recording = False
            elif item.name == "transcript":
                self._saving = False
        elif isinstance(item, SessionStopped):  # the lines stay; the session's marks go
            self.set_saving(transcript=False, audio=False)
            self._streams.clear()
            self._loading.clear()
            self._open.clear()
            self._translation = None
            self._listening = None

    def _stream_notice(self, notice: StreamNotice) -> None:
        if notice.kind in (OPEN, WAITING, HEARD):
            self._talk = notice if notice.kind != OPEN else None
            self._waits = notice.message if notice.kind == WAITING else self._waits
            return
        if notice.kind == LOADING:
            self._partials.pop(notice.source, None)
            self._loading[notice.source] = notice.message
            return
        if notice.kind in (READY, STOPPED):
            self._loading.pop(notice.source, None)
        if notice.kind == READY:  # its device's own mark, if any, stays
            return
        if notice.kind in (LISTENING, CAUGHT_UP):
            self._streams.pop(notice.source, None)
            self._open.add(notice.source)
            return
        if notice.kind == STOPPED:
            self._partials.pop(notice.source, None)
        self._streams[notice.source] = notice

    def hears(self, source: str) -> bool:
        """What is said there now will show: it listens, its device open and its speech model loaded."""
        return source in (self._listening or ()) and source in self._open and source not in self._loading

    def is_speaking(self, source: str) -> bool:
        """A sentence from it is in progress."""
        return source in self._partials

    def newest_line(self, source: str) -> int:
        """Its newest line's number; 0 before its first line of the session."""
        return self._newest.get(source, 0)

    def rows(self) -> list[Row]:
        """The visible rows, oldest first: the newest pairs, then the sentences still being spoken."""
        finals = list(self._finals.values())
        rows = [_final_row(line, len(finals) - 1 - index) for index, line in enumerate(finals)]
        rows += [Row(event.source, event.text, "", PARTIAL_ROW, NONE_STATE, 0, (PARTIAL_ROW, event.source))
                 for event in self._partials.values()]
        rows += [Row(source, words, "", PARTIAL_ROW, NONE_STATE, 0, (PARTIAL_ROW, source))
                 for source, words in self._waiting().items()]
        return rows[-self.pairs:] if self.pairs > 0 else []

    def _waiting(self) -> dict[str, str]:
        """By source, what stands in for its words: its model loads; or, until the first words of the session, it
        listens, so an empty window never looks broken."""
        waiting = dict(self._loading)
        if self._listening and not self._finals and not self._partials:
            for source in (PC_AUDIO, MICROPHONE):
                off = source == MICROPHONE and self._talk  # it waits for its key
                if source in self._listening & self._open and source not in self._streams and not off:
                    waiting.setdefault(source, t("Listening..."))
        return waiting

    def marks(self) -> list[Mark]:
        """The status marks, in a fixed order, each with its label."""
        marks = []
        if self._recording:
            marks.append(Mark(RECORDING, t("REC")))
        if self._saving:
            marks.append(Mark(SAVING, t("Saving", context="mark")))
        if self._listening is not None:
            off = {PC_AUDIO: t("PC audio off"), MICROPHONE: t("Mic off")}  # PC audio first, as everywhere
            marks += [Mark(SOURCE_OFF, label) for source, label in off.items() if source not in self._listening]
            marks += self._talk_mark()
        for source in sorted(self._streams, key=lambda name: name != PC_AUDIO):  # PC audio first
            notice = self._streams[source]
            marks.append(Mark(STREAM_STOPPED if notice.kind == STOPPED else STREAM_TROUBLE, notice.message))
        if self._translation is not None:
            paused = self._translation.kind == PAUSED
            marks.append(Mark(TRANSLATION_PAUSED if paused else KEY_REJECTED_MARK,
                              t("Translation paused") if paused else t("Translator key rejected")))
        return marks

    def _talk_mark(self) -> list[Mark]:
        if self._talk is None or MICROPHONE not in (self._listening or ()):
            return []
        return [Mark(HEARING_YOU if self._talk.kind == HEARD else SOURCE_OFF, self._talk.message)]

    def messages(self) -> list[str]:
        """What the window says about itself now: that it listens or loads, and its marks. A key held to talk says
        nothing new: a screen reader would talk over the user."""
        marks = [self._waits if mark.kind == HEARING_YOU else mark.label for mark in self.marks()]
        return list(dict.fromkeys([*self._waiting().values(), *marks]))

    def set_saving(self, transcript: bool, audio: bool) -> None:
        """What the current session writes: set at Start, and when a switch turns off mid-session."""
        self._saving, self._recording = transcript, audio

    def reset(self) -> None:
        """A new session: an empty window, no stream, translation or "off" marks."""
        self._finals.clear()
        self._newest.clear()
        self._talk = None
        self._partials.clear()
        self._loading.clear()
        self._streams.clear()
        self._open.clear()
        self._translation = None
        self._listening = None
