"""How each English word sounds, and which cannot be said (docs/natural-voice.md F1)."""

import pytest

from realtime_subtitles.speech.english_words import AS_WORDS, EnglishWords, is_for_it, read_list, sentences

LIST = {**{letter: f"<{letter}>" for letter in "abcdefghijklmnopqrstuvwxyz"},
        "the": "ði", "an": "æn", "to": "tu", "and": "ænd", "it": "ɪt", "us": "ˌʌs", "apple": "ˈæpᵊl", "cat": "kˈæt", "boss": "bˈɔs",
        "john": "ʤˈɑn", "nasa": "nˈæsə", "degree": "dəɡɹˈi", "box": "bˈɑks", "city": "sˈɪTi", "want": "wˈɑnt", "stop": "stˈɑp",
        "make": "mˈAk", "love": "lˈʌv", "easy": "ˈizi", "across": "əkɹˈɔs", "roll": "ɹˈOl", "up": "ˈʌp", "well": "wˈɛl",
        "known": "nˈOn", "cafe": "kæfˈA", "a-team": "ˈAtˌim", "go": "ɡˌO", "not": "nˈɑt", "important": "ɪmpˈɔɹᵊnt", "open": "ˈOpᵊn",
        "one": "wˈʌn", "two": "tˈu", "study": "stˈʌdi", "quick": "kwˈɪk", "'s": "z", "list": "lˈɪst", "able": "ˈAbᵊl"}


@pytest.fixture
def words():
    return EnglishWords(LIST)


def said(words, text):
    sounds, unknown = words.sounds(text)
    assert unknown == (), text
    return sounds


@pytest.mark.parametrize("text, sounds", [
    ("The cat.", "ðə kˈæt."), ("The apple!", "ði ˈæpᵊl!"), ("a cat, an apple", "ɐ kˈæt, ɐn ˈæpᵊl"),
    ("to go", "tə ɡˌO"), ("to open", "tʊ ˈOpᵊn"), ("go to.", "ɡˌO tu."),
    ("John's cat", "ʤˈɑnz kˈæt"), ("the cat's", "ðə kˈæts"), ("boss's", "bˈɔsᵻz"), ("John’s", "ʤˈɑnz"),
    ("degrees", "dəɡɹˈiz"), ("boxes", "bˈɑksᵻz"), ("cities", "sˈɪTiz"), ("wanted", "wˈɑntᵻd"), ("stopped", "stˈɑpt"),
    ("loved", "lˈʌvd"), ("making", "mˈAkɪŋ"), ("stopping", "stˈɑpɪŋ"), ("studied", "stˈʌdid"), ("quickly", "kwˈɪkli"),
    ("EasyAcross", "ˈizi əkɹˈɔs"), ("rollup", "ɹˈOlˌʌp"), ("wantlist", "wˈɑntlˌɪst"), ("wantlists", "wˈɑntlˌɪsts"), ("listopen", "lˈɪstˌOpᵊn"), ("stop've", "stˈɑpəv"), ("DeFi", "dˈifˌI"), ("Validators", "vˈælədˌATəɹz"), ("well-known", "wˈɛl nˈOn"), ("A-team", "ˈAtˌim"), ("café", "kæfˈA"),
    ("(the) “cat” — go…", "ðə kˈæt — ɡˌO."), ("* go", "ɡˌO"), ("2 cats", "tˈu kˈæts"),
])
def test_words(words, text, sounds):
    assert said(words, text) == sounds


@pytest.mark.parametrize("text, sounds", [
    ("NASA", "nˈæsə"), ("the FBI", "ðə <f> <b> <i>"), ("an ETF", "ɐn <e> <t> <f>"), ("PCs", "<p> <c>z"), ("US", "<u> <s>"), ("IT", "<i> <t>"),
    ("Go NOT", "ɡˌO nˈɑt"), ("IMPORTANT: go", "ɪmpˈɔɹᵊnt: ɡˌO"), ("THE CAT WANTS IT", "ðə kˈæt wˈɑnts ɪt"), ("I go", "ˌI ɡˌO"),
    ("vitamin C".split()[1], "<c>"), ("OpenAI", "ˈOpᵊn <a> <i>"),
])
def test_capitals(words, text, sounds):
    assert said(words, text) == sounds


@pytest.mark.parametrize("text, unknown", [
    ("listable", ("listable",)), ("openstudy", ("openstudy",)),  # two known words, but a guess
    ("The Kubernetes cat", ("Kubernetes",)), ("zkSNARKs", ("zkSNARKs",)), ("go to a@b.com", ("a@b.com",)), ("3/4/2026", ("3/4/2026",)),
    ("cat ~ cat", ("~",)), ("cat 猫", ("猫",)), ("the 192.168.0.1 cat", ("192.168.0.1",)),
])
def test_what_it_cannot_say_is_named_never_left_out(words, text, unknown):
    assert words.sounds(text)[1] == unknown


def test_where_no_other_voice_can_say_it_it_is_spelled(words):
    assert words.sounds("the zq@b cat", spell_unknown=True) == ("ðə <z> <q> <b> kˈæt", ())


def test_a_text_is_cut_into_sentences_whole_and_not_after_a_short_form():
    text = "Dr. Lee came at 7:30 a.m. today. Did he? “Yes.” He met J. K. Kim in the U.S. office!\nNew line 4.5 here. End"
    cut = sentences(text)
    assert "".join(cut) == text
    assert [one.strip() for one in cut] == ["Dr. Lee came at 7:30 a.m. today.", "Did he?", "“Yes.”",
                                            "He met J. K. Kim in the U.S. office!", "New line 4.5 here.", "End"]


@pytest.mark.parametrize("text, english", [("Hello there.", True), ("café, naïve", True), ("我们先 review 一下", False),
                                           ("Привет", False), ("4.5%", True), ("π is 3.14", False)])
def test_text_in_another_writing_is_not_for_it(text, english):
    assert is_for_it(text) is english


def test_the_list_is_read_from_its_file(tmp_path):
    path = tmp_path / "words.txt"
    path.write_text("cat k ˈ æ t\na-team ˈ A t ˌ i m\n", encoding="utf-8")
    assert read_list(path) == {"cat": "kˈæt", "a-team": "ˈAtˌim"}


def test_the_exceptions_are_small_and_hold_what_josh_asked_for():
    assert {"NASA", "RAM", "NATO"} <= AS_WORDS and len(AS_WORDS) < 120 and all(word.isupper() for word in AS_WORDS)
