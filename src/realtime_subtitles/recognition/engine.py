"""The engine interface every recognition model sits behind (RE1).

Audio goes in as 16 kHz mono float32; partial and final events come out,
each with its text, source, start and end time and a language guess. A model
change is a configuration change, never a code change.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

PARTIAL = "partial"  # may still change while the speaker talks; never translated or saved
FINAL = "final"  # the fixed text of one sentence, closed at a pause

PC_AUDIO = "pc_audio"
MICROPHONE = "microphone"
SHORT_LABELS = {PC_AUDIO: "PC", MICROPHONE: "Mic"}  # the source marks: window, transcript, CLI (TF3, DI3)

EN_ZH = "en_zh"  # a source speaks English and Chinese, also mixed in one sentence
DETECT = "detect"  # what a source is told is spoken when it may be any of the model's languages (issue #2)

CHUNK_SECONDS = 0.48  # audio fed to a recognizer at a time: 480-960 ms, not 160 ms (RE2)


@dataclass(frozen=True)
class Pieces:
    """How an engine takes its audio, in seconds: a piece at a time, the first one longer by the lead."""

    seconds: float = CHUNK_SECONDS
    lead: float = 0.0


@dataclass(frozen=True)
class RecognitionEvent:
    """One partial or final.

    start and end are seconds since the stream began. language is the
    model's own guess ("zh" or "en"), or "" for a model that gives none.
    spoken is what the source was told is spoken: one language's code, DETECT,
    or "" for English and Chinese, told apart line by line (TR3).
    """

    kind: str
    text: str
    source: str
    start: float
    end: float
    language: str
    spoken: str = ""


class Engine(Protocol):
    """What the pipeline needs from any recognition model.

    An engine that wants its audio in other pieces than Pieces() says so in an
    attribute of its own, pieces (pieces_of).
    """

    def accept(self, samples: np.ndarray) -> list[RecognitionEvent]:
        """Take the next 16 kHz mono chunk; return the events it produced."""
        ...

    def finish(self) -> list[RecognitionEvent]:
        """End of the stream: the open sentence becomes a final (SE3)."""
        ...


def pieces_of(engine: Engine) -> Pieces:
    return getattr(engine, "pieces", Pieces())


class SentenceTracker:
    """Turns a streaming model's running text into partial and final events.

    Shared by every streaming engine: new text is a partial, unchanged text
    is not repeated, an endpoint (a pause) closes the sentence as a final.
    """

    def __init__(self, source: str, language: str = "", spoken: str = ""):
        self._source = source
        self._language = language
        self._spoken = spoken
        self._text = ""
        self._start = 0.0
        self._end = 0.0

    def update(self, text: str, start: float, end: float, at_endpoint: bool) -> list[RecognitionEvent]:
        """Report the sentence's current text and times; return new events."""
        events = []
        if text and text != self._text:
            events.append(RecognitionEvent(PARTIAL, text, self._source, start, end, self._language, self._spoken))
        self._text, self._start, self._end = text, start, end
        if at_endpoint:
            events += self.close()
        return events

    def close(self) -> list[RecognitionEvent]:
        """Close the open sentence as a final, if it has any text."""
        if not self._text:
            return []
        final = RecognitionEvent(FINAL, self._text, self._source, self._start, self._end, self._language, self._spoken)
        self._text = ""
        return [final]
