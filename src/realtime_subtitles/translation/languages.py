"""The languages a line can be translated into (issue #2, PRD F1).

languages.toml holds Microsoft Translator's list: code, the language's own
name, its name in each interface language, and its direction
(tools/make_language_list.py). The codes are used throughout translation;
the paid AI models get the English name instead.
"""

import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources

from realtime_subtitles.infra.display_language import pick_language
from realtime_subtitles.infra.wording import ENGLISH as ENGLISH_INTERFACE, SIMPLIFIED, TRADITIONAL

ENGLISH, CHINESE, CHINESE_TRADITIONAL = "en", "zh-Hans", "zh-Hant"


@dataclass(frozen=True)
class Language:
    code: str  # Microsoft's
    own_name: str  # as its speakers write it
    english: str
    simplified: str  # "": Microsoft gives no Chinese name
    traditional: str
    right_to_left: bool

    def name(self, interface: str) -> str:
        """Its name in the interface's language, or its own where there is none."""
        return {ENGLISH_INTERFACE: self.english, SIMPLIFIED: self.simplified, TRADITIONAL: self.traditional}[interface] \
            or self.own_name


@cache
def languages() -> dict[str, Language]:
    """Every language offered, by code, in the order of their English names."""
    table = tomllib.loads(resources.files(__package__).joinpath("languages.toml").read_text(encoding="utf-8"))
    return {code: Language(code, row["own"], row["en"], row.get("zh_Hans", ""), row.get("zh_Hant", ""),
                           row.get("right_to_left", False)) for code, row in table.items()}


def _primary(code: str) -> str:
    return code.split("-")[0].lower()


def same_language(one: str, other: str) -> bool:
    """Variants count as one: Simplified and Traditional Chinese, Brazilian and European Portuguese."""
    return _primary(one) == _primary(other) != ""


def from_windows(tag: str) -> str:
    """The listed language for a Windows locale name such as pt-PT; English when there is none."""
    if _primary(tag) == "zh":
        return CHINESE_TRADITIONAL if pick_language("", tag) == TRADITIONAL else CHINESE
    by_tag = {code.lower(): code for code in languages()}
    parts = tag.lower().split("-")
    for length in range(len(parts), 0, -1):  # fr-CA itself, then fr
        if (found := by_tag.get("-".join(parts[:length]))) is not None:
            return found
    return next((code for code in languages() if same_language(code, tag)), ENGLISH)  # mn-MN: the one Mongolian listed
