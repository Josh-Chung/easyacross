"""Lines in other languages than English and Chinese: where they are cut, how wide they are, what is cleaned
(issue #2, docs/more-languages-prd.md F10)."""

import queue
import re

import numpy as np
import pytest

from realtime_subtitles.audio.devices import INPUT
from realtime_subtitles.pipeline.sentence_lines import CJK, WORD, SentenceLines, after_words, cut_points, width
from realtime_subtitles.pipeline.stream_worker import StreamWorker
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, FINAL, MICROPHONE, PARTIAL, RecognitionEvent
from tests.pipeline.test_stream_worker import RATE, FakeStream, Opener, RecordingEngine, device, drain, run


def pieces(text: str, after_numbers: bool = False) -> list[str]:
    ends = cut_points(text, after_numbers) + [len(text)]
    return [text[a:b].strip() for a, b in zip([0] + ends[:-1], ends) if text[a:b].strip()]


@pytest.mark.parametrize("text, wide", [
    ("こんにちは", 5), ("カレー", 3), ("人々", 2), ("안녕하세요", 5), ("你好", 2),  # a character each
    ("l'école", 2), ("déjà vu", 4), ("Привет, мир", 4), ("xin chào", 4), ("İstanbul'da", 2),
    ("मौसम अच्छा है", 6), ("كيف حالُك", 4), ("3.5", 2), ("東京 Tower", 4)])
def test_a_character_of_chinese_japanese_or_korean_counts_1_and_any_other_word_2(text, wide):
    assert width(text) == wide


@pytest.mark.parametrize("text, expected", [
    ("今日は暑いです。水をください", ["今日は暑いです。", "水をください"]),
    ("안녕하세요. 저는 학생입니다", ["안녕하세요.", "저는 학생입니다"]),
    ("Ça va ? Oui", ["Ça va ?", "Oui"]),
    ("كيف حالك؟ أنا بخير", ["كيف حالك؟", "أنا بخير"]),
    ("मैं ठीक हूँ। आप कैसे हैं", ["मैं ठीक हूँ।", "आप कैसे हैं"]),
    ("Das war am 3. Oktober. Danach", ["Das war am 3. Oktober.", "Danach"]),  # a number's period ends nothing
    ("あ" * 31 + "、" + "い" * 5, ["あ" * 31 + "、", "い" * 5]),  # past 30, a comma cuts at once
    ("가" * 25 + ", " + "나" * 20, ["가" * 25 + ",", "나" * 20]),  # past 40, at the last comma that fits
    (" ".join(["كلمة"] * 16) + "، ثم", [" ".join(["كلمة"] * 16) + "،", "ثم"]),
    (" ".join(["كلمة"] * 16) + "؛ ثم", [" ".join(["كلمة"] * 16) + "؛", "ثم"])])
def test_lines_are_cut_at_each_script_s_own_marks(text, expected):
    assert pieces(text) == expected


def test_in_english_and_chinese_a_period_after_a_number_still_ends_the_sentence():
    assert pieces("It was 2024. Then", after_numbers=True) == ["It was 2024.", "Then"]


@pytest.mark.parametrize("spoken, lines", [("", ["Am 3.", "Oktober."]), ("de", ["Am 3. Oktober."]), (DETECT, ["Am 3. Oktober."])])
def test_what_the_source_was_told_decides_about_the_period_after_a_number(spoken, lines):
    class Engine:
        def finish(self):
            return [RecognitionEvent(FINAL, "Am 3. Oktober.", MICROPHONE, 0.0, 1.0, "", spoken)]

    assert [event.text for event in SentenceLines(Engine()).finish()] == lines


def test_a_reworded_line_goes_on_after_as_many_words_in_any_script():
    assert after_words("오늘 날씨가 좋네요", 2) == "날씨가 좋네요"  # a Korean syllable is a word of its own (RE8)
    assert after_words("nous étions à la plage", 2) == "à la plage"
    assert after_words("मैं ठीक हूँ", 1) == "ठीक हूँ"


OLD_CHARACTER = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")  # what sentence_lines.py counted before issue #2
OLD_WORD = re.compile(r"[A-Za-z0-9]+(?:['\u2019.,\-][A-Za-z0-9]+)*")


def test_no_text_the_english_and_chinese_models_can_write_is_counted_in_a_new_way():
    """So its lines are cut exactly as before: every token of both models, alone and inside a line."""
    tokens = []
    for key in ("x-asr-zh-en-480ms-int8", "x-asr-zh-en-480ms"):
        spec = models.load_model_spec(key)
        path = spec.path_of(models.model_dir(spec), "tokens")
        if not path.exists():
            pytest.skip(f"{key} is not in the data folder")
        tokens += [line.rsplit(" ", 1)[0] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    changed = [token for token in tokens
               if CJK.findall(token) != OLD_CHARACTER.findall(token) or WORD.findall(token) != OLD_WORD.findall(token)]
    assert len(tokens) > 5000 and changed == []


@pytest.mark.parametrize("spoken, text, shown", [
    ("fr", "nous nous levons", "nous nous levons"), ("ja", "ここここ", "ここここ"), (DETECT, "the the end", "the the end"),
    ("en", "the the end", "the end"), ("", "我我觉得", "我觉得")])
def test_repeats_are_cleaned_only_where_english_or_chinese_is_spoken(spoken, text, shown):
    out = queue.Queue()
    events = [RecognitionEvent(PARTIAL, text, MICROPHONE, 0.0, 0.5, "", spoken)]
    stream = FakeStream(device(INPUT, 1), [np.full(RATE, 0.1, np.float32)])
    run(StreamWorker(MICROPHONE, Opener(stream), RecordingEngine(events), out), 0.3)
    assert [item.text for item in drain(out) if isinstance(item, RecognitionEvent)] == [shown]
