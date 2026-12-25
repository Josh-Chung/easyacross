"""Which language a finished line is in, told from its text on this PC (issue #2, PRD F15).

With Detect automatically the model does not pass on the language it heard,
so it is worked out here: by the letters where a language has its own
(Japanese, Korean, Russian, Ukrainian), by common small words in the
languages of Latin letters. Only a clear line gets an answer; a short or
mixed one gets "", and then nothing is suggested. English, Turkish and
Vietnamese are told only so that they are not taken for another language.

LanguageRun counts the lines of one source: RUN_OF_LINES clear lines in a
row in one language make it certain. An unclear line neither counts nor
breaks the run.
"""

import re
from collections import Counter

RUN_OF_LINES = 3  # Josh, 2026-12-26
MOST = 0.5  # the share of a line's letters a script must have
WORDS_NEEDED = 2  # different small words of one language that make a line clear
LEAD = 2  # and this many more than of any other language

_LETTERS = {"ja": re.compile("[\u3041-\u3096\u30a1-\u30fa]"), "ko": re.compile("[\uac00-\ud7a3\u1100-\u11ff\u3131-\u318e]"),
            "cyrillic": re.compile("[\u0400-\u04ff]"), "han": re.compile("[\u4e00-\u9fff\u3400-\u4dbf]")}
_ONLY_UKRAINIAN, _ONLY_RUSSIAN = re.compile("[іїєґ]"), re.compile("[ыэъё]")
_WORD = re.compile(r"[^\W\d_]+")
_SMALL_WORDS = {language: frozenset(words.split()) for language, words in {
    "en": "the and is are was were of to in that this it you he she they we with for have has had not but on at be do "
          "what will would can from there my your his her their our as an a i so just by or if who which been",
    "fr": "le la les un une des du de et est sont était je tu il elle nous vous ils elles ne pas que qui dans pour sur "
          "avec ce cette ces mais ou où au aux se sa son ses mon ma mes ton ta tes votre vos notre nos plus très bien "
          "c d l j n s qu m t y en être avoir fait faire suis ai as a ont été comme tout si leur par quoi oui",
    "de": "der die das und ist sind war waren ich du er sie es wir ihr nicht ein eine einen einem einer eines zu mit "
          "auf für von dem den des im in an auch aber wie was wenn dass noch nur so hat haben habe wird werden kann "
          "sich bei nach aus oder mein dein sein unser ja nein mir dir uns als um am zum zur vom über sehr hier",
    "es": "el la los las un una unos unas de del y es son era yo tú él ella nosotros ellos no que en por para con se "
          "su sus mi mis tu tus lo le les me te nos pero como más muy está están esta este esto eso hay ya si sí al o "
          "fue ser ha han he qué cuando donde porque también todo vez estamos tiene tengo hacer bueno gracias primera",
    "it": "il lo la i gli le un uno una di del della dei delle degli dello e è sono era io tu lui lei noi voi loro non "
          "che in per con su da dal dalla nel nella nelle sul sulla si ci mi ti vi ma come più molto questo questa "
          "quello quella ha hanno ho hai anche o se al alla alle ai perché cosa essere stato stata siamo abbiamo fare prima grazie bene",
    "pt": "o a os as um uma uns umas de do da dos das e é são era eu tu ele ela nós eles elas você vocês não que em no "
          "na nos nas por pelo pela para com se seu sua seus suas meu minha mas como mais muito está estão este esta "
          "isso isto há já ao à aos às ou foi ser tem têm também quando porque estamos temos fazer obrigado obrigada muita primeira vez",
    "nl": "de het een en is zijn was waren ik jij je hij zij ze wij we jullie niet van te dat die in op met voor aan "
          "er maar ook als om naar bij uit door dan nog wel geen heeft hebben heb wordt worden kan mijn jouw haar ons "
          "onze deze dit wat of over zo hier daar u",
    "tr": "ve bir bu da de için ile çok ne var yok ben sen o biz siz değil gibi daha ama olarak olan mi mı ki kadar "
          "sonra her en",
    "vi": "là của và có không được một những này cho người trong với các đã tôi anh em cô ông bà chúng ta đó thì mà ở "
          "như khi rất cũng"}.items()}
_OWN_LETTERS = {"es": "ñ¿¡", "pt": "ãõ", "de": "ß", "tr": "ğış", "vi": "ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữự"}


def line_language(text: str) -> str:
    """The language text is clearly in, as its short code, or ""."""
    text = text.lower()
    letters = sum(character.isalpha() for character in text)
    count = {name: len(pattern.findall(text)) for name, pattern in _LETTERS.items()}
    if letters == 0:
        return ""
    if count["ja"] >= 2 and count["ja"] + count["han"] > MOST * letters:
        return "ja"
    if count["ko"] >= 2 and count["ko"] > MOST * letters:
        return "ko"
    if count["cyrillic"] > MOST * letters:
        ukrainian, russian = len(_ONLY_UKRAINIAN.findall(text)), len(_ONLY_RUSSIAN.findall(text))
        return "uk" if ukrainian > russian else "ru" if russian > ukrainian else ""
    words = Counter(_WORD.findall(text))
    found = {language: sum(word in small for word in words) for language, small in _SMALL_WORDS.items()}
    for language, own in _OWN_LETTERS.items():
        found[language] += LEAD * any(letter in text for letter in own)
    (best, hits), (_, next_hits) = sorted(found.items(), key=lambda item: -item[1])[:2]
    return best if hits >= WORDS_NEEDED and hits - next_hits >= LEAD else ""


class LanguageRun:
    """One source's clear lines in a row."""

    def __init__(self):
        self._language, self._lines = "", 0

    def add(self, text: str) -> str:
        """Another finished line; the language that is now certain, or ""."""
        language = line_language(text)
        if not language:
            return ""
        self._lines = self._lines + 1 if language == self._language else 1
        self._language = language
        return language if self._lines >= RUN_OF_LINES else ""
