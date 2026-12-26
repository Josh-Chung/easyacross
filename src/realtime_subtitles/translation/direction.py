"""Which language a line is in, and which it goes into (TR3; issue #2, docs/more-languages-prd.md F3).

Targets is the rule: a line goes into your language, or into the second one
when it is already in yours. What a line is in depends on what its source was
told is spoken: one language is that language; with DETECT the translator
tells (translator.py); English and Chinese are told apart here, by counting.

Chinese characters are counted against English words, the larger count wins.
"这个 PR 我等下 review" has 5 Chinese characters and 2 English words, so it is
Chinese and, for a Chinese user, is translated into English.

A tie goes to the recognizer's language guess. The default model gives no
guess, so a tie then follows the previous line from the same source (a speaker
usually stays in one language), and with no previous line it counts as
Chinese (Josh's choice, 2026-12-10; MEMORY Decision Memory).
"""

from dataclasses import dataclass

from realtime_subtitles.pipeline.stumbles import CHINESE as CHINESE_CHARACTER, TOKEN
from realtime_subtitles.translation.languages import CHINESE, ENGLISH, same_language


@dataclass(frozen=True)
class Targets:
    """What lines go into: your language, or the second one when the line is already in yours."""

    yours: str
    second: str = ""  # "": off

    def for_language(self, language: str) -> str:
        """The language a line in this one goes into; "": nowhere, it is in yours and there is no second one."""
        return self.second if same_language(language, self.yours) else self.yours


def counted_language(text: str, guess: str = "", previous: str = "") -> str:
    """CHINESE or ENGLISH for one final that may mix the two; guess and previous settle a tie."""
    chinese = len(CHINESE_CHARACTER.findall(text))
    english = sum(1 for token in TOKEN.findall(text)
                  if not CHINESE_CHARACTER.fullmatch(token) and any(c.isalpha() for c in token))
    if chinese != english:
        return CHINESE if chinese > english else ENGLISH
    for hint in (guess, previous):
        if same_language(hint, ENGLISH) or same_language(hint, CHINESE):
            return ENGLISH if same_language(hint, ENGLISH) else CHINESE
    return CHINESE


def lookup_target(text: str, targets: Targets) -> str:
    """The language selected text is tried in first (PRD F8). The translator tells what it is in; this only saves a
    Chinese user's Chinese text the first, useless way. Text that could be either is tried in yours."""
    language = counted_language(text, previous=ENGLISH)
    return (targets.for_language(language) if language == CHINESE else "") or targets.yours
