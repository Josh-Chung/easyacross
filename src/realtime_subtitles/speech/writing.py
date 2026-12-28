"""The language of a text by its writing (docs/read-aloud.md, F4).

Microsoft's translator names the language of selected text; the paid ones do
not, and a text may stay untranslated. Then its letters tell: kana is
Japanese, hangul Korean, and so on. Latin letters count as English, so a
French text gets an English voice: a known limit.
"""

import unicodedata
from collections import Counter

from realtime_subtitles.translation.direction import counted_language
from realtime_subtitles.translation.languages import ENGLISH

# How Unicode names a letter begins with its writing; the language read for it is the one with the most speakers.
WRITINGS = {"HIRAGANA": "ja", "KATAKANA": "ja", "HANGUL": "ko", "CYRILLIC": "ru", "ARABIC": "ar", "HEBREW": "he",
            "GREEK": "el", "THAI": "th", "DEVANAGARI": "hi", "BENGALI": "bn", "TAMIL": "ta", "TELUGU": "te"}
KANA_SHARE = 0.1  # Japanese mixes kana with Chinese characters; a Chinese text may quote one の


def written_language(text: str) -> str:
    """The language code for the writing most of text is in; "" when it has no letters or none known here."""
    writings = Counter(unicodedata.name(character, "").split(" ")[0] for character in text if character.isalpha())
    if not writings:
        return ""
    if writings["HIRAGANA"] + writings["KATAKANA"] > KANA_SHARE * writings.total():
        return "ja"
    most = writings.most_common(1)[0][0]
    return counted_language(text, previous=ENGLISH) if most in ("LATIN", "CJK") else WRITINGS.get(most, "")
