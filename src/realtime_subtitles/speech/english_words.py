"""English text as the natural voice's own sounds, or the words it cannot say (docs/natural-voice.md F1).

The voice says sounds, not letters, and left to itself the library skips a
word its list does not hold without telling anyone. So the app works the
sounds out first: numbers become words (english_numbers.py), each word is
looked up, then tried as a known word with an ending, two known words in one,
or, in capitals, letter by letter. What is still unknown is named, and the
reader gives the sentence to Windows' voice: no word is ever left out.

The sounds are the ones of the voice's word list (misaki's, Apache-2.0).
"""

import re
import unicodedata
from pathlib import Path

from realtime_subtitles.speech.english_numbers import ONES, SHORT_FORMS, written_out

# Words in capitals that are said as words; any other is said letter by letter (Josh, 2027-01-02)
AS_WORDS = frozenset((
    # short names
    "NASA NATO OPEC UNESCO UNICEF FIFA NASDAQ SWAT AIDS COVID "
    # computers and money
    "RAM ROM SIM PIN LAN VAT GIF JPEG LASER RADAR SQL FOMO YOLO ASAP OK "
    # said louder, not shorter
    "NO NOT YES ALL ANY AND OR BUT IF THE THIS THAT THESE NOW NEW NEVER ALWAYS ONLY MUST CAN DO DON'T VERY STOP START FREE OPEN "
    "CLOSED SALE READ NOTE TIP HOW WHY WHAT WHEN WHERE YOU YOUR MY WE ARE IS WAS WILL TO FOR FROM WITH IN ON OFF OUT UP BIG BEST "
    "GOOD BAD MORE LESS ONE TWO").split())
# Common words the voice's list has not; theirs wins where it has one
ADDED = {"validator": "vˈælədˌATəɹ", "ethereum": "əθˈɪɹiəm", "defi": "dˈifˌI", "dao": "dˈW", "stablecoin": "stˈAbᵊlkˌYn", "nakamoto": "nˌɑkəmˈOTO",
         "microsoft": "mˈIkɹəsˌɔft", "iphone": "ˈIfˌOn", "github": "ɡˈɪthˌʌb", "chatgpt": "ʧˈæt ʤˌi pˌi tˈi", "ctrl": "kəntɹˈOl", "hotkey": "hˈɑtkˌi",
         "config": "kənfˈɪɡ", "los": "lˌɔs", "hong": "hˈɑŋ", "kong": "kˈɑŋ", "non": "nˈɑn", "multi": "mˈʌlti", "permissionless": "pəɹmˈɪʃənləs"}
# One half of two known words read as one is always one of these: any two would make "repriced" from "repr" and "iced"
_JOINING = ("up out in off on down over back time line list cycle chart book map chain ware word page work stream test mark board space "
            "key frame store path file name base flow tool code coin light side set light load sheet site room house day way life "
            "ball block bench data drop head hand land note paper pass point road show span stop top war water web").split()
SPELLED_MOST = 5  # a longer word in capitals is a word said louder
_WEAK = {"a": "ɐ", "an": "ɐn", "i": "ˌI"}  # as they are said inside a sentence
_VOWELS = "AIOQWYaiuæɑɒɔəɚɛɜɪʊʌᵻɐ"
_HISSING, _VOICELESS = "szʃʒʧʤ", "ptkfθ"
_SIGNS = {"@": "at", ".": "dot", "/": "slash", "+": "plus", "=": "equals", "%": "percent", "#": "number", "-": "dash", "_": "underscore"}
_WORD = r"[A-Za-z]+(?:[-'][A-Za-z]+)*"
_PIECE = re.compile(rf"(?P<word>{_WORD})(?![\w@])|(?P<pause>[.,!?;:…—]+)|(?P<silent>[\s\"'()\[\]{{}}*•_`-]+)|(?P<other>\S+)")
_PLAIN = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "«": '"', "»": '"', "–": "—", "−": "-", "\u00a0": " ", "\u200b": ""})
_END = re.compile(r"[.!?]+[\"'”’)\]]*\s+|\n+\s*")
_NOT_AN_END = re.compile(rf"(?:\b(?:{'|'.join(SHORT_FORMS)}|St|No|e\.g|i\.e|[A-Z]))\.\s+$")
_MAYBE_NO_END = re.compile(r"\b(?:[A-Za-z]\.){2,}\s+$")  # U.S., a.m.: the sentence goes on with a small letter


def read_list(path: Path) -> dict[str, str]:
    """The voice's word list: each word, then its sounds with spaces between them."""
    lines = (line.split() for line in path.read_text(encoding="utf-8").splitlines())
    return {word: "".join(sounds) for word, *sounds in lines}


def is_for_it(text: str) -> bool:
    """Whether every letter of text is a Latin one."""
    return all(unicodedata.name(letter, "").startswith("LATIN") for letter in text if letter.isalpha())


def sentences(text: str) -> list[str]:
    """text in order, whole, cut after each sentence; not after Dr. or U.S."""
    cut, begin = [], 0
    for end in _END.finditer(text):
        so_far = text[begin:end.end()]
        goes_on = "\n" not in end[0] and (_NOT_AN_END.search(so_far) or (
            _MAYBE_NO_END.search(so_far) and text[end.end():end.end() + 1].islower()))
        if not goes_on:
            cut.append(so_far)
            begin = end.end()
    return cut + [text[begin:]] * (begin < len(text))


class EnglishWords:
    def __init__(self, words: dict[str, str]):
        self._words = {**ADDED, **words}

    def sounds(self, text: str, spell_unknown: bool = False) -> tuple[str, tuple[str, ...]]:
        """(what the voice should say, the words it cannot say). spell_unknown: those are said sign by sign."""
        text = unicodedata.normalize("NFKC", text).translate(_PLAIN)
        loud = text.isupper() and len(re.findall(_WORD, text)) > 2  # a whole text in capitals: words said louder
        plain = "".join(mark for mark in unicodedata.normalize("NFD", written_out(text)) if not unicodedata.combining(mark))
        said: list[str] = []
        unknown: list[str] = []
        found = [piece for piece in _PIECE.finditer(plain) if piece.lastgroup != "silent"]
        for index, piece in enumerate(found):
            if piece.lastgroup == "pause":
                said.append(piece[0][0] if said else "")
                if piece[0][0] == "—":
                    said[-1] = " —"
                continue
            sounds = self._word(piece[0], loud) if piece.lastgroup == "word" else None
            following = found[index + 1] if index + 1 < len(found) else None
            if piece[0] == "A" and (following is None or following.lastgroup != "word"):
                sounds = self._words.get("a")  # the letter
            if sounds is None and spell_unknown:
                sounds = self._sign_by_sign(piece[0])
            if sounds is None:
                unknown.append(piece[0])
            else:
                said.append(" " + sounds)
        return self._joined(said), tuple(unknown)

    @staticmethod
    def _joined(said: list[str]) -> str:
        """the and to, by the sound that follows them."""
        for index, sounds in enumerate(said):
            after = said[index + 1].lstrip(" ˈˌ") if index + 1 < len(said) else ""
            vowel = bool(after) and after[0] in _VOWELS
            if sounds == " ði":
                said[index] = " ði" if vowel else " ðə"
            elif sounds == " tu" and after and after[0].isalpha():
                said[index] = " tʊ" if vowel else " tə"
        return "".join(said).strip()

    def _word(self, word: str, loud: bool = False) -> str | None:
        small = word.lower()
        if word.isupper() and len(word) > 1 and not loud and word not in AS_WORDS and "'" not in word and "-" not in word:
            if len(word) <= SPELLED_MOST or self._known(small) is None:
                return self._spelled(small)
        if re.fullmatch(r"[A-Z]{2,}s", word):
            return self._known(word[:-1].lower()) + "z" if word[:-1] in AS_WORDS else self._spelled(small[:-1]) + "z"  # PCs
        if small in _WEAK:
            return _WEAK[small]
        if (known := self._known(small)) is not None:
            return known
        parts = word.split("-") if "-" in word else re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z']+", word)  # EasyAcross
        if len(parts) > 1 and "".join(parts) == word.replace("-", "") and all(len(part) > 1 or "-" in word for part in parts):
            sounds = [self._word(part) for part in parts]
            return None if None in sounds else " ".join(sounds)
        return None

    def _sign_by_sign(self, piece: str) -> str:
        """Where no other voice can say it: its letters and digits, and the signs that have a name."""
        names = (sign.lower() if sign.isascii() and sign.isalpha() else ONES[int(sign)] if sign.isdecimal() else
                 _SIGNS.get(sign, "") for sign in piece)
        return " ".join(self._words[name] for name in names if name in self._words)

    def _spelled(self, small: str) -> str:
        return " ".join(self._words[letter] for letter in small)

    def _known(self, small: str) -> str | None:
        """In the list, or made from a word in it."""
        if small in self._words:
            return self._words[small]
        if small.endswith("'s"):
            return self._with_s(self._known(small[:-2]))
        for ending, sound in (("'ve", "əv"), ("'ll", "əl"), ("'d", "əd")):
            if small.endswith(ending) and (base := self._known(small.removesuffix(ending))):
                return base + sound
        for ending, sound in (("s", self._with_s), ("ed", self._with_ed), ("ing", lambda base: base and base + "ɪŋ"),
                              ("ly", lambda base: base and base + "li")):
            if small.endswith(ending) and len(small) > len(ending) + 2:
                for base in self._bases(small, ending):
                    if base in self._words:
                        return sound(self._words[base])
        for half in _JOINING:  # rollup, lifecycle, allowlists, timeline
            for first, second in ((small.removesuffix(half), half), (small.removesuffix(half + "s"), half + "s"),
                                  (half, small.removeprefix(half))):
                if first + second == small and len(first) > 2 and len(second) > 1 and second not in ("est", "able") and first in self._words and (
                        joined := self._words.get(second) or second == half + "s" and self._with_s(self._words.get(half))):
                    return self._words[first] + joined.replace("ˈ", "ˌ")
        return None

    @staticmethod
    def _bases(small: str, ending: str) -> list[str]:
        """What small may be made from: degrees, boxes, cities; stopped, loved, studied; making."""
        stem = small[:-len(ending)]
        if ending == "ly":
            return [stem]
        if ending == "s":
            return [stem, *([stem[:-1]] if stem.endswith("e") else []), *([stem[:-2] + "y"] if stem.endswith("ie") else [])]
        twice = [stem[:-1]] if len(stem) > 3 and stem[-1] == stem[-2] else []
        return [stem, stem + "e", *twice, *([stem[:-1] + "y"] if stem.endswith("i") else [])]

    @staticmethod
    def _with_s(base: str | None) -> str | None:
        return base and base + ("ᵻz" if base[-1] in _HISSING else "s" if base[-1] in _VOICELESS else "z")

    @staticmethod
    def _with_ed(base: str | None) -> str | None:
        return base and base + ("ᵻd" if base[-1] in "tdT" else "t" if base[-1] in _VOICELESS + "sʃʧ" else "d")
