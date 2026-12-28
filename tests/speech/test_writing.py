"""F4 (docs/read-aloud.md): the language of a text whose translator does not name it, from its writing."""

import pytest

from realtime_subtitles.speech.writing import written_language


@pytest.mark.parametrize(("text", "language"), [
    ("look this up", "en"), ("Déjà vu", "en"),  # Latin letters: English, a known limit
    ("查一下", "zh-Hans"), ("这个 PR 我等下 review", "zh-Hans"), ("I met 小明 at the station", "en"),
    ("東京に行きます", "ja"), ("カタカナ", "ja"), ("안녕하세요", "ko"),
    ("Привет", "ru"), ("مرحبا", "ar"), ("שלום", "he"), ("Γειά", "el"), ("สวัสดี", "th"), ("नमस्ते", "hi"),
    ("2026", ""), ("...", ""), ("", ""),
])
def test_a_text_s_writing_names_its_language(text, language):
    assert written_language(text) == language
