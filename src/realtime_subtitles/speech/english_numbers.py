"""Numbers, dates, prices, units and short forms in English text, written as the words a reader says.

For the natural voice, which knows words only (docs/natural-voice.md F1):
"$98,250" becomes "ninety eight thousand two hundred fifty dollars". What has
no sure reading -- an address, a version, a date that is the 3rd of April or
the 4th of March -- is left as it is: english_words.py then finds a digit or a
sign it cannot say, and the sentence goes to Windows' voice.
"""

import re

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen").split()
_TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()
_SCALES = ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred"))
_ORDINALS = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
             "twelve": "twelfth"}
_MONTHS = ("January February March April May June July August September October November December").split()
_MONTH = {**{month: month for month in _MONTHS}, **{month[:3]: month for month in _MONTHS}, "Sept": "September"}
_MONEY = {"$": ("dollar", "dollars", "cent", "cents"), "€": ("euro", "euros", "cent", "cents"),
          "£": ("pound", "pounds", "penny", "pence"), "¥": ("yen", "yen", "", "")}
_LARGE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion", "t": "trillion"}
_UNITS = {"km": "kilometer", "m": "meter", "cm": "centimeter", "mm": "millimeter", "kg": "kilogram", "g": "gram", "mg": "milligram",
          "lb": "pound", "lbs": "pound", "KB": "kilobyte", "MB": "megabyte", "GB": "gigabyte", "TB": "terabyte",
          "ms": "millisecond", "kW": "kilowatt", "GHz": "gigahertz", "MHz": "megahertz", "Hz": "hertz", "Mbps": "megabit per second",
          "kbps": "kilobit per second", "mph": "mile per hour", "min": "minute", "hrs": "hour", "ft": "foot"}
_SAME = {"megahertz", "gigahertz", "hertz"}
SHORT_FORMS = {"Dr": "Doctor", "Mr": "Mister", "Mrs": "Missus", "Ms": "Miz", "Prof": "Professor", "vs": "versus", "etc": "et cetera",
               "approx": "approximately", "Inc": "Incorporated", "Ltd": "Limited", "Jr": "Junior", "Sr": "Senior",
               "Mt": "Mount", "dept": "department", "est": "established"}
_NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_FREE = r"(?<![\w.,/:@#-])"  # a number that is not part of something longer
_END = r"(?![\w@]|[.,/:-]\d)"
_KEPT = re.compile(r"\S*(?:://|www\.|@)\S*|\S*\d+(?:\.\d+){2,}\S*|\b\d{1,4}/\d{1,2}/\d{1,4}\b|\b0x\w+")  # no sure reading


def cardinal(number: int) -> str:
    if number < 20:
        return _ONES[number]
    if number < 100:
        return _TENS[number // 10] + (f" {_ONES[number % 10]}" if number % 10 else "")
    size, name = next(scale for scale in _SCALES if number >= scale[0])
    return f"{cardinal(number // size)} {name}" + (f" {cardinal(number % size)}" if number % size else "")


def ordinal(number: int) -> str:
    before, _, last = cardinal(number).rpartition(" ")
    last = _ORDINALS.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return f"{before} {last}".strip()


def _year(number: int) -> str:
    high, low = divmod(number, 100)
    if number % 1000 < 10:
        return cardinal(number)
    return f"{cardinal(high)} " + ("hundred" if not low else f"oh {_ONES[low]}" if low < 10 else cardinal(low))


def _many(words: str) -> str:
    """More than one: nineties, feet, miles per hour."""
    first, *rest = words.split(" ", 1)
    first = "feet" if first == "foot" else first if first in _SAME else first[:-1] + "ies" if first.endswith("y") else first + "s"
    return " ".join([first, *rest])


def _digits(text: str) -> str:
    return " ".join(_ONES[int(digit)] for digit in text)


def _number(text: str) -> str:
    whole, _, part = text.replace(",", "").partition(".")
    if len(whole) > 15 or (len(whole) > 1 and whole[0] == "0"):  # a code or a telephone number: digit by digit
        return _digits(whole) + (f" point {_digits(part)}" if part else "")
    return cardinal(int(whole)) + (f" point {_digits(part)}" if part else "")


def _money(found: re.Match) -> str:
    sign, amount, large, after = found["sign"], found["amount"], found["large"], found["after"]
    one, many, cent, cents = _MONEY[sign]
    thing = one if after else many  # a five thousand dollar fee
    if large:
        return f"{_number(amount)} {_LARGE.get(large.lower(), large.lower())} {thing}{after or ''}"
    whole, _, part = amount.replace(",", "").partition(".")
    if len(part) == 2 and cent:
        said = [f"{cardinal(int(whole))} {one if int(whole) == 1 else many}"] if int(whole) else []
        said += [f"{cardinal(int(part))} {cent if int(part) == 1 else cents}"] if int(part) else []
        return (" and ".join(said) or f"zero {many}") + (after or "")
    return f"{_number(amount)} {one if amount == '1' else thing}{after or ''}"


def _time(found: re.Match) -> str:
    hour, minute, half = int(found["hour"]), int(found["minute"]), (found["half"] or "").replace(".", "").upper()
    if hour > 24 or minute > 59:
        return found[0]
    said = "" if not minute and half else "o'clock" if not minute else f"oh {_ONES[minute]}" if minute < 10 else cardinal(minute)
    return " ".join(filter(None, (cardinal(hour), said, " ".join(half))))


def _date(month: str, day: str, year: str | None) -> str:
    return f"{_MONTH[month]} {ordinal(int(day))}" + (f", {_year(int(year))}" if year else "")


def _iso(found: re.Match) -> str:
    year, month, day = (int(part) for part in found.groups())
    return _date(_MONTHS[month - 1], str(day), str(year)) if 1 <= month <= 12 and 1 <= day <= 31 else found[0]


def _unit(found: re.Match) -> str:
    name = _UNITS[found["unit"]]
    return f"{_number(found['amount'])} {name if found['amount'] == '1' else _many(name)}"


def _many_last(words: str) -> str:
    before, _, last = words.rpartition(" ")
    return f"{before} {_many(last)}".strip()


def _bare(found: re.Match) -> str:
    text = found[0]
    return _year(int(text)) if re.fullmatch(r"(?:1[1-9]|20)\d\d", text) else _number(text)


_MONTH_NAME = "(" + "|".join(sorted(_MONTH, key=len, reverse=True)) + r")\.?"
_HALF = r"(?:\s?(?P<half>[ap]\.?m\b\.?(?=\W|$)|[AP]\.?M\b\.?(?=\W|$)))"
_STEPS = (
    (r"\b(?:[A-Z]\.){2,}", lambda found: found[0].replace(".", "")),  # U.S.
    (r"\be\.g\.,?", "for example"), (r"\bi\.e\.,?", "that is"),
    (r"(?<=[A-Z][a-z]{2} )St\.|(?<=[a-z]{3} )St\.", "Street"), (r"\bSt\.(?= [A-Z])", "Saint"),
    (rf"\b({'|'.join(SHORT_FORMS)})\.(?=\W|$)", lambda found: SHORT_FORMS[found[1]]),
    (r"\bNo\.\s?(?=\d)|#(?=\d)", "number "),
    (r"\b24/7\b", "twenty four seven"),
    (rf"{_FREE}(\d{{4}})-(\d\d)-(\d\d){_END}", _iso),
    (rf"\b{_MONTH_NAME} (\d{{1,2}})(?:st|nd|rd|th)?(?:,? (\d{{4}}))?{_END}", lambda found: _date(*found.groups())),
    (rf"{_FREE}(\d{{1,2}})(?:st|nd|rd|th)? {_MONTH_NAME}(?: (\d{{4}}))?{_END}", lambda found: _date(found[2], found[1], found[3])),
    (rf"{_FREE}(?P<hour>\d{{1,2}}):(?P<minute>\d\d){_HALF}?(?![\w:])", _time),
    (rf"{_FREE}(\d{{1,2}}){_HALF}", lambda found: f"{cardinal(int(found[1]))} {' '.join(found['half'].replace('.', '').upper())}"),
    (rf"(?P<sign>[$€£¥])(?P<amount>{_NUMBER})(?:\s?(?P<large>million|billion|trillion|thousand|bn|[kKmMbBtT])\b)?"
     r"(?P<after> (?:fee|bill|note|coin|price|deal|loan|fine|gift|prize|investment)\b)?(?![\w@]|[.,/:]\d)", _money),
    (rf"{_FREE}((?:1[1-9]|20)?[1-9]0)s\b", lambda found: _many_last(_year(int(found[1])) if len(found[1]) > 2 else cardinal(int(found[1])))),
    (rf"{_FREE}(\d+)(?:st|nd|rd|th)\b", lambda found: ordinal(int(found[1]))),
    (rf"{_FREE}({_NUMBER})\s?[-–]\s?({_NUMBER})(?=\s?%)", r"\1 to \2"), (rf"{_FREE}(\d+)\s?[-–]\s?(\d+){_END}", r"\1 to \2"),
    (rf"(?<![\w.,/:)])[-−](?={_NUMBER})", "minus "),
    (rf"(?<![\w,/:@#-])({_NUMBER})\s?%", lambda found: f"{_number(found[1])} percent"),
    (rf"(?<![\w,/:@#-])({_NUMBER})\s?°\s?([CF])\b", lambda found: f"{_number(found[1])} degree{'' if found[1] == '1' else 's'} "
     + {"C": "celsius", "F": "fahrenheit"}[found[2]]),
    (rf"{_FREE}(?P<amount>{_NUMBER})\s?(?P<unit>{'|'.join(sorted(_UNITS, key=len, reverse=True))})\b(?!['’/])", _unit),
    (rf"{_FREE}({_NUMBER})[xX×]\b(?!\d)", lambda found: f"{_number(found[1])} times"),
    (rf"{_FREE}1/2{_END}", "one half"), (rf"{_FREE}1/4{_END}", "one quarter"), (rf"{_FREE}3/4{_END}", "three quarters"),
    (r"\b([A-Za-z]+)-(?=\d+(?:\.\d+)?\b)", r"\1 "),  # GPT-4
    (r"\b([A-Z]{2,}|[a-z]{3,}|[A-Z][a-z]{2,})(\d{1,4})\b", r"\1 \2"),  # MP3
    (r"\b(\d{1,3})([A-Z])\b", r"\1 \2"),  # 3D
    (r"(?<![\w.])([B-Z])(\d{1,2})\b(?!\.\d)", r"\1 \2"),  # B2; not A1, which would sound like "a one"
    (rf"{_FREE}(?:{_NUMBER}){_END}", _bare),
    (r"\b(\w+)&(?=\w)", r"\1 and "), (r"(?<=\s)&(?=\s)", "and"), (r"(?<=[A-Za-z])/(?=[A-Za-z])", " "),
    (r"(?<=\w) \+ (?=\w)", " plus "), (r"(?<=\w) = (?=\w)", " equals "),
)
_COMPILED = tuple((re.compile(pattern), with_) for pattern, with_ in _STEPS)


def written_out(text: str) -> str:
    """text with what it writes in signs written in words, where there is one sure way to say it."""
    parts, at = [], 0
    for kept in _KEPT.finditer(text):
        parts += [_steps(text[at:kept.start()]), kept[0]]
        at = kept.end()
    return "".join([*parts, _steps(text[at:])])


def _steps(text: str) -> str:
    for pattern, with_ in _COMPILED:
        text = pattern.sub(with_, text)
    return text
