"""When to ask "This sounds like Japanese. Switch?" (issue #2, PRD F15; details agreed by Josh, 2026-12-26).

Only a source that detects its language is watched, and only a language that
a re-read model hears better is offered. No is kept until the app closes, for
that source and language; a question nobody answers is not asked again in
that session. Nothing changes without the user's click.
"""

from typing import NamedTuple

from realtime_subtitles.pipeline.line_language import LanguageRun
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT


class Offer(NamedTuple):
    source: str
    language: str


class LanguageOffers:
    """Used from the GUI thread only."""

    def __init__(self):
        self._refused: set[Offer] = set()  # No: until the app closes
        self.new_session()

    def new_session(self) -> None:
        self._asked: set[Offer] = set()
        self._runs: dict[str, LanguageRun] = {}
        self._seen: set[int] = set()

    def forget(self, source: str) -> None:
        """What the source speaks was changed: its count starts again."""
        self._runs.pop(source, None)

    def line(self, line, asking: bool = False) -> Offer | None:
        """A finished line, which comes again with its translation: the question to ask now, if any. While another
        one shows (asking), it waits for a later line."""
        final = line.final
        if final.spoken != DETECT or line.number in self._seen:
            return None
        self._seen.add(line.number)
        language = self._runs.setdefault(final.source, LanguageRun()).add(final.text)
        offer = Offer(final.source, language)
        if asking or not models.is_reread(language) or offer in self._refused | self._asked:
            return None
        self._asked.add(offer)
        return offer

    def refuse(self, offer: Offer) -> None:
        self._refused.add(offer)
