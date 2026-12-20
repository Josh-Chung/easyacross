"""Mixed error rate (audio-and-recognition.md RE4).

Chinese is scored per character and English per word, in one alignment: the
text becomes a list of tokens -- each Chinese character, each English word or
number -- and the errors are the edit distance (substitutions, deletions and
insertions) between the reference's tokens and the recognizer's. Punctuation,
letter case and full-width forms do not count. Japanese and Korean count per
character too, and every other script per word, as the maker of the model of
many languages counts them (issue #2).
"""

import re
import unicodedata
from dataclasses import dataclass

from realtime_subtitles.pipeline.text_units import CHARACTER, LETTERS

# A character that counts by itself, or a word of any other script, with inner apostrophes (I'm).
TOKEN = re.compile(rf"[{CHARACTER}]|{LETTERS}(?:'{LETTERS})*")


@dataclass(frozen=True)
class Score:
    errors: int
    reference_tokens: int

    @property
    def rate(self) -> float:
        return self.errors / self.reference_tokens

    def __add__(self, other: "Score") -> "Score":
        """Files add up by tokens, so a long file weighs more than a short one."""
        return Score(self.errors + other.errors, self.reference_tokens + other.reference_tokens)


def tokens(text: str) -> list[str]:
    """Chinese, Japanese and Korean characters and lower-case words, punctuation dropped."""
    text = unicodedata.normalize("NFKC", text).replace("\u2019", "'").lower()
    return TOKEN.findall(text)


def _last_row(reference: list[str], hypothesis: list[str]) -> list[int]:
    """The edit distance from the whole reference to each beginning of the hypothesis."""
    previous = list(range(len(hypothesis) + 1))
    for row, wanted in enumerate(reference, 1):
        current = [row]
        for column, heard in enumerate(hypothesis, 1):
            current.append(min(previous[column] + 1, current[column - 1] + 1, previous[column - 1] + (wanted != heard)))
        previous = current
    return previous


def _edit_distance(reference: list[str], hypothesis: list[str]) -> int:
    return _last_row(reference, hypothesis)[-1]


def first_units_right(reference: str, hypothesis: str, count: int) -> int:
    """How many of the reference's first count tokens the recognizer has right, whatever follows them:
    the first words after a pause are a streaming model's weak spot (issue #2)."""
    wanted = tokens(reference)[:count]
    return max(0, len(wanted) - min(_last_row(wanted, tokens(hypothesis))))


def score(reference: str, hypothesis: str) -> Score:
    """The recognizer's errors against the reference text."""
    wanted = tokens(reference)
    if not wanted:
        raise ValueError("the reference text has nothing to score")
    return Score(_edit_distance(wanted, tokens(hypothesis)), len(wanted))
