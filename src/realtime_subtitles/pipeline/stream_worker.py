"""One source's live stream: a capture thread, its backlog, a recognizer thread.

Capture (CA1-CA5): open_device finds the device afresh each time and opens
it read-only; its frames become 16 kHz mono on the chosen input channel
(CA2). While a loopback device sends nothing (CA4), or no device is open at
all -- busy (CA3) or unplugged (CA5) -- silence keeps the stream on the
session clock, so the open sentence still closes and both sources share one
clock (SE2). A device that refuses to open, or fails while being read, is
tried again every few seconds; it never crashes the app. After Windows'
devices change (audio/host.py) the device is opened again at once, and a
missing one is looked for every quarter second, so it resumes within about
a second of returning. Every notice is logged, without text (B1).

Recognition: audio goes to the engine in the pieces it wants (RE2), cut at
fixed places on the session's clock, the microphone's half a piece after PC
audio's: two sources on one large model then never work at the same moment,
whenever each one starts. Lines are one sentence each while that setting is
on, and a switch applies at the end of the line in progress
(docs/one-sentence-per-line.md). Each line in English or Chinese is cleaned
of stumble repeats and fillers while that setting is on; a final left empty
goes on with no text, so its sentence closes without a line
(docs/repeated-word-cleanup.md). Past 3 seconds of backlog the stream shows a
falling-behind mark and drops partials until it catches up (RE7). A failing
recognizer stops its own stream only (CA1).

The engine may come later, while its model loads, and another one may take
its place while the stream listens (issue #2, docs/more-languages-prd.md F5
and F6): the open sentence closes as a line, and the new engine hears from
the moment it is there. Until then nothing is recognized, but the device
stays open and the audio file gets every sound.

While the app reads a lookup aloud, silence takes the place of what the
device gives, so its voice becomes no line and reaches no file, and the
stream keeps its time (pipeline/own_voice.py). PC audio goes on where
Windows can leave the voice out of it (pipeline/two_ways.py).

A microphone that is off but ready for hold to talk is left out the same way
while its key is up (pipeline/hold_to_talk.py).

Everything leaves through one queue: RecognitionEvents and StreamNotices.
While audio saving is on, the session's audio file (output/audio_file.py)
gets the same 16 kHz audio the recognizer hears, silence included, each
piece at its place on the session's clock (AF2, AF3); in full quality it gets
a copy of its own (pipeline/full_copy.py).
"""

import queue
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass, replace

import numpy as np

from realtime_subtitles.audio.capture import POLL_SECONDS
from realtime_subtitles.audio.convert import ALL_CHANNELS, INPUT_1, RECOGNIZER_RATE, Resampler, to_mono
from realtime_subtitles.audio.devices import LOOPBACK, DeviceMissing
from realtime_subtitles.audio.host import DevicesChanged
from realtime_subtitles.audio.watchdog import silence_frames_needed
from realtime_subtitles.infra.log import log_event
from realtime_subtitles.infra.wording import t
from realtime_subtitles.pipeline.full_copy import full_copy
from realtime_subtitles.pipeline.hold_to_talk import OPEN, WAITING, HoldToTalk
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.pipeline.sentence_lines import SentenceLines
from realtime_subtitles.pipeline.stumbles import CLEANED, remove_stumbles
from realtime_subtitles.pipeline.two_ways import on_the_clock, settled
from realtime_subtitles.recognition.backlog import AudioBacklog
from realtime_subtitles.recognition.engine import MICROPHONE, PARTIAL, PC_AUDIO, Engine, Pieces, RecognitionEvent, pieces_of

RETRY_SECONDS = 3.0  # CA3: a busy device is tried again this often
# A missing device is only looked for in the host's list, so looking often costs nothing (CA5)
MISSING_RETRY_SECONDS = 0.25
TAKE_SECONDS = 0.1  # how long the recognizer waits for a chunk before looking up
DROP_SECONDS = 0.1  # with no engine yet, audio is let go in steps this long, so a new engine begins at the present

# A stream's states and events, as the user sees them
LISTENING = "listening"
BUSY = "busy"
DISCONNECTED = "disconnected"
FALLING_BEHIND = "falling_behind"
CAUGHT_UP = "caught_up"
STOPPED = "stopped"
LOADING = "loading"  # no engine yet, or no longer: its speech model is loading
READY = "ready"  # the engine it was loading is there
SILENCED = "silenced"  # it hears nothing while the app reads a lookup aloud


def source_label(source: str) -> str:
    """A source's name, in the interface's language (issue #5)."""
    return {PC_AUDIO: t("PC audio"), MICROPHONE: t("Microphone")}[source]


def stream_message(kind: str, source: str) -> str:
    """A stream notice's words, each a whole sentence so a translation may order it its own way (issue #5)."""
    name = source_label(source)
    return {
        LISTENING: t("{source} listening", source=name),
        BUSY: t("{source} in use by another program", source=name),
        DISCONNECTED: t("{source} disconnected", source=name),
        FALLING_BEHIND: t("{source} is falling behind", source=name),
        CAUGHT_UP: t("{source} has caught up", source=name),
        STOPPED: t("{source} stopped: recognition failed", source=name),
        LOADING: t("Loading the speech model..."),  # shown in the source's own row
        READY: t("{source}: the speech model is ready", source=name),
        SILENCED: t("{source} paused while reading aloud", source=name),
    }[kind]


@dataclass(frozen=True)
class StreamNotice:
    """A change in one stream's state, with the words the user sees."""

    source: str
    kind: str
    message: str


def _close_quietly(stream) -> None:
    try:
        stream.close()
    except OSError:  # an unplugged device may fail even to close
        pass


def _coming(engine: Engine | Future) -> Future:
    """An engine, there now or later, as something to wait for."""
    if isinstance(engine, Future):
        return engine
    there = Future()
    there.set_result(engine)
    return there


def silence_in_front(pieces: Pieces, source: str, begins: int = 0) -> int:
    """How many samples of silence an engine hears before its first sound, which is sample number begins of the
    session: its pieces then end at the same places on the session's clock whenever it begins."""
    piece = round(pieces.seconds * RECOGNIZER_RATE)
    return (begins - (piece // 2 if source == MICROPHONE else 0)) % piece


class _Hearing:
    """One engine at work from a place in the stream on: the pieces it is given, and its times on the session's clock."""

    def __init__(self, engine: Engine, source: str, begins: int, one_sentence: bool):
        """begins: the place of the first sample it will hear, counted from the session's start."""
        pieces = pieces_of(engine)
        self._piece = round(pieces.seconds * RECOGNIZER_RATE)
        in_front = silence_in_front(pieces, source, begins)
        self._silence = np.zeros(in_front, np.float32)  # stands for the first piece's part before it began
        self.wants = self._piece - in_front + round(pieces.lead * RECOGNIZER_RATE)  # samples of sound, next time
        self._zero = (begins - in_front) / RECOGNIZER_RATE  # where its time 0 falls on the session's clock
        self._begins = begins / RECOGNIZER_RATE
        self._lines = SentenceLines(engine, one_sentence)  # one sentence per line (docs/one-sentence-per-line.md)

    def choose(self, one_sentence: bool) -> None:
        self._lines.choose(one_sentence)

    def accept(self, samples: np.ndarray) -> list[RecognitionEvent]:
        if self._silence.size:
            samples, self._silence = np.concatenate([self._silence, samples]), self._silence[:0]
        self.wants = self._piece
        return self._placed(self._lines.accept(samples))

    def finish(self) -> list[RecognitionEvent]:
        return self._placed(self._lines.finish())

    def _placed(self, events: list[RecognitionEvent]) -> list[RecognitionEvent]:
        """No line begins before its engine began to hear."""
        return [replace(event, start=max(self._begins, event.start + self._zero),
                        end=max(self._begins, event.end + self._zero)) for event in events]


class StreamWorker:
    """Listens to one source from start() to stop()."""

    def __init__(self, source: str, open_device, engine: Engine | Future, out: queue.Queue,
                 input_channel: str = INPUT_1, clean_up: bool = True, retry_seconds: float = RETRY_SECONDS, tap=None,
                 one_sentence: bool = True, own_voice: OwnVoice | None = None, talk: HoldToTalk | None = None):
        self._source = source
        self._open_device = open_device  # () -> an open CaptureStream; raises DeviceMissing or OSError
        self._engine = _coming(engine)
        self._asked: queue.SimpleQueue = queue.SimpleQueue()  # engines to take its place, the last one counts
        self._one_sentence = one_sentence
        self._out = out
        self._input_channel = input_channel
        self._clean_up = clean_up
        self._retry_seconds = retry_seconds
        self._tap = tap  # the session's audio file, or None: tap.add(source, position, samples)
        self._full = full_copy(tap, source)  # the copy a file in full quality wants instead of the recognizer's
        self._own_voice = own_voice or OwnVoice()  # with none given, one that never speaks
        self._talk = talk  # the microphone's: whether what it hears may go on; None for a source always heard
        self._told = (OPEN, "")  # the talk state the window knows
        self._silenced = False  # the last read may have held the app's voice
        self._backlog = AudioBacklog(RECOGNIZER_RATE)
        self._stopping = threading.Event()
        self._threads: list[threading.Thread] = []
        self._state = ""
        self._session_start = 0.0
        self._joined_at = 0.0

    def start(self, session_start: float, joined_at: float = 0.0) -> None:
        """Start listening; times count from session_start, a time.monotonic() reading.

        A source switched on mid-session joins at joined_at seconds: its engine
        hears only what comes after, never silence for the time before, and its
        events are moved onto the session's clock."""
        self._session_start = session_start
        self._joined_at = joined_at
        self._threads = [
            threading.Thread(target=self._capture, name=f"capture-{self._source}", daemon=True),
            threading.Thread(target=self._recognize, name=f"recognize-{self._source}", daemon=True),
        ]
        for thread in self._threads:
            thread.start()

    def set_one_sentence(self, on: bool) -> None:
        """The user's switch, from any thread: it applies at the end of the line in progress."""
        self._one_sentence = on

    def change_engine(self, engine: Engine | Future) -> None:
        """Another engine from now on, from any thread: the open sentence closes as a line; the device stays open."""
        self._asked.put(_coming(engine))

    def stop(self) -> None:
        """Release the device, recognize what is left, close the open sentence (SE3)."""
        self._stopping.set()
        for thread in self._threads:
            thread.join()

    def _notify(self, kind: str, **details) -> None:
        log_event(kind, self._source, **details)
        self._out.put(StreamNotice(self._source, kind, stream_message(kind, self._source)))

    def _set_state(self, kind: str, **details) -> None:
        if kind != self._state:
            self._state = kind
            self._notify(kind, **details)

    def _open(self, after_change: bool):
        try:
            stream = self._open_device()
        except DeviceMissing:
            self._set_state(DISCONNECTED)
            return None
        except OSError:  # held by another program, or its format changed under us
            self._set_state(BUSY)
            return None
        self._set_state(LISTENING, device=stream.device.display_name)
        if after_change:
            log_event("device_reopened", self._source, device=stream.device.display_name)
        return stream

    def _retry_delay(self) -> float:
        return MISSING_RETRY_SECONDS if self._state == DISCONNECTED else self._retry_seconds

    def _put(self, samples: np.ndarray, position: int) -> int:
        """Hand on audio that starts at position on the session's clock; returns how many samples."""
        self._backlog.put(samples)
        if self._tap is not None and self._full is None:
            self._tap.add(self._source, position, samples)
        return samples.size

    def _put_silence(self, count: int, position: int) -> int:
        if count <= 0:
            return 0
        if self._full is not None:
            self._full.silence_until(position + count)
        return self._put(np.zeros(count, dtype=np.float32), position)

    def _without_own_voice(self, frames: np.ndarray, left_out: bool) -> np.ndarray:
        """What was just read, or as much silence if it may hold the app's voice. The first read after the voice may
        still bring what the device had stored, so it is silence too. left_out: the voice cannot be in it."""
        silenced = not left_out and self._own_voice.may_be_heard(self._source)
        if silenced and self._state == LISTENING:
            self._set_state(SILENCED)
        elif not silenced and self._state == SILENCED:
            self._set_state(LISTENING)
        before, self._silenced = self._silenced, silenced
        return np.zeros_like(frames) if silenced or (before and not left_out) else frames

    def _is_heard(self) -> bool:
        """Whether what the device gives now may go on. The window is told each change; the log never is."""
        if self._talk is None:
            return True
        state = self._talk.state()
        if (now := (state, self._talk.words(state))) != self._told:
            self._told = now
            self._out.put(StreamNotice(self._source, *now))
        return state != WAITING

    def _capture(self) -> None:
        written = round(self._joined_at * RECOGNIZER_RATE)  # 16 kHz samples, counted on the session's clock
        if self._full is not None:
            self._full.silence_until(written)
        stream, resampler, retry_at = None, None, 0.0
        heard_at = 0.0  # session time of the device's last packet, for the watchdog (CA4)
        after_change = False  # Windows' devices changed since this stream last had its device
        try:
            while not self._stopping.is_set():
                elapsed = time.monotonic() - self._session_start
                self._is_heard()  # the window follows the key with no device open too
                if stream is None:
                    written += self._put_silence(round(elapsed * RECOGNIZER_RATE) - written, written)
                    if time.monotonic() >= retry_at:
                        stream = self._open(after_change)
                        if stream is not None:
                            resampler, after_change = Resampler(stream.device.sample_rate), False
                            if self._full is not None:
                                self._full.opened(stream.device.sample_rate)
                            continue
                        retry_at = time.monotonic() + self._retry_delay()
                    self._stopping.wait(POLL_SECONDS)
                    continue
                try:
                    frames = stream.read_ready()
                    frames = self._without_own_voice(frames, getattr(stream, "voice_left_out", False))
                    if not self._is_heard():
                        frames = np.zeros_like(frames)
                except DevicesChanged:  # the host restarted PortAudio: open the device again now
                    _close_quietly(stream)
                    stream, retry_at, after_change = None, 0.0, True
                    continue
                except OSError:
                    _close_quietly(stream)
                    stream = None
                    self._set_state(BUSY)
                    retry_at = time.monotonic() + self._retry_seconds
                    continue
                if frames.size:
                    heard_at = time.monotonic() - self._session_start  # now, not elapsed: a busy PC can hold a read up
                    choice = ALL_CHANNELS if stream.device.kind == LOOPBACK else self._input_channel
                    samples = resampler.process(to_mono(frames, stream.device.channels, choice))
                    converted = samples.size
                    if (owed := getattr(stream, "owed", None)) is not None:  # it came another way than before
                        owed = round(owed * RECOGNIZER_RATE / stream.device.sample_rate)
                        samples = on_the_clock(settled(samples, owed), written, heard_at)
                    if self._full is not None:
                        self._full.sound(frames, stream.device.channels, choice, moved=samples.size - converted)
                    written += self._put(samples, written)
                    continue
                if stream.device.kind == LOOPBACK:  # nothing plays: feed silence (CA4)
                    needed = silence_frames_needed(elapsed, written, RECOGNIZER_RATE, elapsed - heard_at)
                    written += self._put_silence(needed, written)
                self._stopping.wait(POLL_SECONDS)
        finally:
            if stream is not None:
                _close_quietly(stream)
            self._backlog.close()

    def _last_asked(self) -> Future | None:
        asked = None
        while not self._asked.empty():
            asked = self._asked.get()
        return asked

    def _recognize(self) -> None:
        place = round(self._joined_at * RECOGNIZER_RATE)  # the next sample's, counted from the session's start
        hearing, coming, behind = None, self._engine, False
        self._engine = None  # only the engine at work is held, so one whose place is taken lets its model go
        announced = not coming.done()
        try:
            if announced:
                self._notify(LOADING)
            while not self._backlog.drained:
                if (asked := self._last_asked()) is not None:
                    if hearing is not None:
                        said = self._backlog.take_waiting()  # before the change: it belongs to the line that closes
                        place += said.size
                        self._forward(hearing.accept(said) + hearing.finish(), keep_partials=False)
                    hearing, coming, announced = None, asked, True
                    self._notify(LOADING)
                if coming is not None and coming.done():
                    hearing, coming = _Hearing(coming.result(), self._source, place, self._one_sentence), None
                    if announced:
                        self._notify(READY)
                samples = self._backlog.take(hearing.wants if hearing else round(DROP_SECONDS * RECOGNIZER_RATE),
                                             timeout=TAKE_SECONDS)
                if samples is None:
                    continue
                place += samples.size
                if self._backlog.falling_behind != behind:
                    behind = not behind
                    self._notify(FALLING_BEHIND if behind else CAUGHT_UP)
                if hearing is not None:
                    hearing.choose(self._one_sentence)
                    self._forward(hearing.accept(samples), keep_partials=not behind)
            if hearing is not None:
                self._forward(hearing.finish(), keep_partials=False)
        except Exception as error:  # the model failed, or never loaded: stop this stream, never the other (CA1)
            self._notify(STOPPED, error=type(error).__name__)
            self._stopping.set()

    def _forward(self, events: list[RecognitionEvent], keep_partials: bool) -> None:
        for event in events:
            if event.kind == PARTIAL and not keep_partials:
                continue
            text = remove_stumbles(event.text) if self._clean_up and event.spoken in CLEANED else event.text
            if text or event.kind != PARTIAL:  # a final with no words still closes the line the window shows
                self._out.put(event if text == event.text else replace(event, text=text))
