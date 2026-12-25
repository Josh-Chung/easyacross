"""Which language a finished line is in, from its text (issue #2, PRD F15)."""

import pytest

from realtime_subtitles.pipeline.line_language import LanguageRun, line_language

CLEAR = {
    "ja": ["今日はとても良い天気ですね。", "東京に行きました。", "コンピューターを買いました。"],
    "ko": ["오늘은 날씨가 정말 좋네요.", "내일 다시 만나요.", "이 PR은 나중에 볼게요."],
    "fr": ["Je ne sais pas où il est.", "C'est la première fois que nous venons ici.", "Vous avez raison, mais il est tard."],
    "de": ["Ich weiß nicht, wo er ist.", "Das ist nicht der richtige Weg.", "Wir haben heute keine Zeit, aber morgen."],
    "es": ["No sé dónde está el niño.", "Es la primera vez que estamos en la ciudad.", "¿Qué hora es?"],
    "it": ["Non so dove sono gli altri.", "Questa è la prima volta che siamo nella città.", "Ho fame, ma non ho soldi."],
    "pt": ["Eu não sei onde ele está.", "Você não tem tempo para isso?", "As crianças estão na escola."],
    "nl": ["Ik weet niet waar hij is.", "Dat is het beste wat we hebben.", "Wij zijn nog niet klaar met het werk."],
    "ru": ["Я не знаю, где он был вчера.", "Это очень хороший вопрос."],
    "uk": ["Я не знаю, де він був учора.", "Це дуже цікаве питання."],
    "en": ["I do not know where he is.", "This is the first time that we are here."],
}


@pytest.mark.parametrize("language, line", [(language, line) for language, lines in CLEAR.items() for line in lines])
def test_a_clear_line_is_told(language, line):
    assert line_language(line) == language


@pytest.mark.parametrize("line", ["", "...", "10:30", "OK.", "Paris", "你好，世界", "这个 PR 我等下 review", "La casa.", "Москва",
                                  "He said bonjour to everyone in Paris 東京 ."])
def test_a_short_mixed_or_other_line_suggests_nothing(line):
    assert line_language(line) in ("", "en")


def test_three_clear_lines_in_a_row_make_it_certain():
    run = LanguageRun()
    assert [run.add(line) for line in CLEAR["ja"]] == ["", "", "ja"]
    assert run.add("また明日お会いしましょう。") == "ja"  # still, for a question that had to wait


def test_another_language_starts_the_count_again_and_an_unclear_line_does_not():
    run = LanguageRun()
    lines = [*CLEAR["fr"][:2], CLEAR["en"][0], CLEAR["fr"][0], "Oui.", CLEAR["fr"][1], CLEAR["fr"][2]]
    assert [run.add(line) for line in lines] == ["", "", "", "", "", "", "fr"]
