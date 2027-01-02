"""Numbers, dates, prices and short forms written as the words a reader says (docs/natural-voice.md F1)."""

import pytest

from realtime_subtitles.speech.english_numbers import cardinal, ordinal, written_out


@pytest.mark.parametrize("number, words", [
    (0, "zero"), (7, "seven"), (13, "thirteen"), (40, "forty"), (99, "ninety nine"), (100, "one hundred"),
    (250, "two hundred fifty"), (1000, "one thousand"), (98250, "ninety eight thousand two hundred fifty"),
    (21000000, "twenty one million"), (1000000007, "one billion seven")])
def test_cardinal(number, words):
    assert cardinal(number) == words


@pytest.mark.parametrize("number, words", [
    (1, "first"), (2, "second"), (3, "third"), (5, "fifth"), (8, "eighth"), (9, "ninth"), (12, "twelfth"), (20, "twentieth"),
    (21, "twenty first"), (100, "one hundredth"), (30, "thirtieth")])
def test_ordinal(number, words):
    assert ordinal(number) == words


@pytest.mark.parametrize("text, said", [
    ("On March 3, 2026, Bitcoin rose 4.5% to $98,250.",
     "On March third, twenty twenty six, Bitcoin rose four point five percent to ninety eight thousand two hundred fifty dollars."),
    ("It costs $4.50, or $1.", "It costs four dollars and fifty cents, or one dollar."),
    ("They raised $1.5 million and €20M.", "They raised one point five million dollars and twenty million euros."),
    ("A $5K fee, ¥300 or £0.99", "A five thousand dollar fee, three hundred yen or ninety nine pence"),
    ("the 1st, 2nd and 21st of May", "the first, second and twenty first of May"),
    ("Meet at 7:30 a.m. or 9:05 PM", "Meet at seven thirty A M or nine oh five P M"),
    ("at 7:00, then 19:45", "at seven o'clock, then nineteen forty five"),
    ("since 1998, in 2005 and 2000", "since nineteen ninety eight, in two thousand five and two thousand"),
    ("the 1990s and the 80s", "the nineteen nineties and the eighties"),
    ("2026-03-03", "March third, twenty twenty six"),
    ("3 March 2026", "March third, twenty twenty six"),
    ("5-10 people, pages 3–4", "five to ten people, pages three to four"),
    ("It is -5°C or 23 °F.", "It is minus five degrees celsius or twenty three degrees fahrenheit."),
    ("1 km, 5 km, 16 GB, 3.5mm", "one kilometer, five kilometers, sixteen gigabytes, three point five millimeters"),
    ("1,234,567 blocks", "one million two hundred thirty four thousand five hundred sixty seven blocks"),
    ("0.05 BTC", "zero point zero five BTC"),
    ("Call 007", "Call zero zero seven"),
    ("GPT-4 and MP3, 3D", "GPT four and MP three, three D"),
    ("Dr. Lee vs. Mr. Kim, e.g. here", "Doctor Lee versus Mister Kim, for example here"),
    ("the U.S. office", "the US office"),
    ("St. John lives on Main St. now", "Saint John lives on Main Street now"),
    ("B2 or F8", "B two or F eight"),
    ("R&D & more", "R and D and more"),
    ("and/or", "and or"),
    ("#1 in 24/7 help", "number one in twenty four seven help"),
    ("2x faster, 1/2 cup, 3/4 done", "two times faster, one half cup, three quarters done"),
    ("A plain sentence, with no number.", "A plain sentence, with no number."),
])
def test_written_out(text, said):
    assert written_out(text) == said


@pytest.mark.parametrize("text", ["3/4/2026", "192.168.0.1", "a@b.com", "https://example.com/a1", "v2.0.4", "0x3fA9", "A1"])
def test_what_has_no_sure_reading_keeps_its_signs_so_it_is_never_guessed(text):
    """english_words finds a digit or a sign left, and the sentence goes to Windows' voice."""
    assert any(not (letter.isalpha() or letter in " .,") for letter in written_out(text))
