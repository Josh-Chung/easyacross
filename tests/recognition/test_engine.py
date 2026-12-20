"""Partial and final events from a streaming recognizer (RE1).

SentenceTracker holds the rule every streaming engine shares, so it is tested
here without a model: new text is a partial, a pause (endpoint) makes it a
final, and finishing the stream closes the open sentence (SE3). The
transducer engine's care of its decoding state is tested over a scripted
recognizer, also without a model.
"""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from realtime_subtitles.recognition import sherpa_engine
from realtime_subtitles.recognition.engine import DETECT, FINAL, PARTIAL, PC_AUDIO, RecognitionEvent, SentenceTracker
from realtime_subtitles.recognition.models import load_model_spec
from realtime_subtitles.recognition.sherpa_engine import SherpaTransducerEngine


class FakeStream:
    def __init__(self):
        self.fed = []  # the samples given, chunk by chunk
        self.options = {}

    def set_option(self, key, value):
        self.options[key] = value

    def accept_waveform(self, rate, samples):
        self.fed.append(samples)

    def input_finished(self):
        pass


class ScriptedRecognizer:
    """Stands in for sherpa-onnx: per decode, (text, start, end) in its stream's own seconds and whether it is an endpoint."""

    def __init__(self, script):
        self.script, self.streams, self.resets, self._now = list(script), [], 0, ("", 0.0, 0.0, False)

    def create_stream(self):
        self.streams.append(FakeStream())
        return self.streams[-1]

    def is_ready(self, stream):
        return False

    def decode_stream(self, stream):
        pass

    def get_result_all(self, stream):
        self._now = self.script.pop(0) if self.script else ("", 0.0, 0.0, False)
        text, start, end, _ = self._now
        return SimpleNamespace(text=text, start_time=start, timestamps=[0.0, end - start] if text else [])

    def is_endpoint(self, stream):
        return self._now[3]

    def reset(self, stream):
        self.resets += 1


def test_an_endpoint_that_heard_nothing_starts_a_fresh_decoding_state_on_the_same_clock():
    """A minute without speech left the old state losing the next 2.5 s of speech (fixed 2026-12-12)."""
    recognizer = ScriptedRecognizer([
        ("你好", 0.0, 0.8, False), ("你好", 0.0, 0.9, True),  # a spoken endpoint: the state only resets
        ("", 0.0, 0.0, True),  # nothing heard: a fresh state, given the third second again, so its clock starts 2 s in
        ("再见", 0.2, 0.7, False), ("再见", 0.2, 0.9, True),
    ])
    engine = SherpaTransducerEngine(load_model_spec("x-asr-zh-en-480ms"), Path("unused"), PC_AUDIO, recognizer=recognizer)
    seconds = [np.full(16000, n, np.float32) for n in range(5)]  # each second marked by its number
    events = [event for chunk in seconds for event in engine.accept(chunk)]
    assert [(e.kind, e.text, round(e.start, 2), round(e.end, 2)) for e in events] == [
        (PARTIAL, "你好", 0.0, 0.8), (FINAL, "你好", 0.0, 0.9), (PARTIAL, "再见", 2.2, 2.7), (FINAL, "再见", 2.2, 2.9)]
    assert recognizer.resets == 2 and len(recognizer.streams) == 2  # each spoken endpoint resets; the silent one starts afresh
    fresh = recognizer.streams[1]  # it holds the second it was made in, where speech may begin unheard, and then the rest
    assert [int(chunk[0]) for chunk in fresh.fed] == [2, 3, 4]


def test_new_text_is_a_partial_and_unchanged_text_is_not_repeated():
    tracker = SentenceTracker(PC_AUDIO)
    first = tracker.update("Four score", 0.5, 1.2, at_endpoint=False)
    again = tracker.update("Four score", 0.5, 1.2, at_endpoint=False)
    assert first == [RecognitionEvent(PARTIAL, "Four score", PC_AUDIO, 0.5, 1.2, "")]
    assert again == []


def test_an_endpoint_makes_the_open_text_a_final():
    tracker = SentenceTracker(PC_AUDIO)
    tracker.update("Four score", 0.5, 1.2, at_endpoint=False)
    events = tracker.update("Four score and seven", 0.5, 2.0, at_endpoint=True)
    assert [event.kind for event in events] == [PARTIAL, FINAL]
    assert events[-1] == RecognitionEvent(FINAL, "Four score and seven", PC_AUDIO, 0.5, 2.0, "")


def test_a_silent_endpoint_makes_no_final():
    assert SentenceTracker(PC_AUDIO).update("", 0.0, 0.0, at_endpoint=True) == []


def test_after_a_final_the_same_words_start_a_new_sentence():
    tracker = SentenceTracker(PC_AUDIO)
    tracker.update("yes", 0.5, 0.9, at_endpoint=True)
    assert tracker.update("yes", 3.0, 3.4, at_endpoint=False) == [
        RecognitionEvent(PARTIAL, "yes", PC_AUDIO, 3.0, 3.4, "")
    ]


def test_finishing_closes_the_open_sentence_as_a_final():
    tracker = SentenceTracker(PC_AUDIO)
    tracker.update("a new nation", 4.0, 5.5, at_endpoint=False)
    assert tracker.close() == [RecognitionEvent(FINAL, "a new nation", PC_AUDIO, 4.0, 5.5, "")]
    assert tracker.close() == []


def test_the_spoken_language_is_set_on_every_decoding_state_a_stream_uses():
    """Issue #2: the model of many languages is told the language per stream; a fresh state must be told again."""
    recognizer = ScriptedRecognizer([("", 0.0, 0.0, True), ("はい", 0.0, 0.5, False)])
    spec = load_model_spec("nemotron-3.5-asr-streaming-0.6b-560ms")
    engine = SherpaTransducerEngine(spec, Path("unused"), PC_AUDIO, recognizer=recognizer, language="ja")
    for _ in range(2):
        engine.accept(np.zeros(8960, np.float32))
    assert [stream.options for stream in recognizer.streams] == [{"language": "ja"}, {"language": "ja"}]


def test_a_model_told_no_language_gets_no_language_option():
    recognizer = ScriptedRecognizer([])
    SherpaTransducerEngine(load_model_spec("x-asr-zh-en-480ms"), Path("unused"), PC_AUDIO, recognizer=recognizer)
    assert recognizer.streams[0].options == {}


def test_an_engine_s_events_carry_what_it_was_told_is_spoken_never_as_a_guess():
    """The translator needs to know: one language, detect, or "" for English and Chinese told apart by counting."""
    spec = load_model_spec("nemotron-3.5-asr-streaming-0.6b-560ms")
    for told, option in (("ja", "ja"), (DETECT, "auto")):  # "auto" is sherpa-onnx's own word
        recognizer = ScriptedRecognizer([("はい", 0.0, 0.5, False)])
        engine = SherpaTransducerEngine(spec, Path("unused"), PC_AUDIO, recognizer=recognizer, language=told)
        assert [(event.spoken, event.language) for event in engine.accept(np.zeros(8960, np.float32))] == [(told, "")]
        assert recognizer.streams[0].options == {"language": option}


def test_a_model_is_loaded_with_its_own_blank_penalty(monkeypatch):
    asked = []
    monkeypatch.setattr(sherpa_engine.sherpa_onnx.OnlineRecognizer, "from_transducer", lambda **given: asked.append(given))
    for key in ("x-asr-zh-en-480ms", "nemotron-3.5-asr-streaming-0.6b-560ms"):
        sherpa_engine.load_transducer(load_model_spec(key), Path("unused"))
    assert [given["blank_penalty"] for given in asked] == [0.0, 2.0]


def test_a_fresh_decoding_state_is_given_the_model_s_lead_too_so_it_stays_in_step():
    """The model starts a piece only once it has lead_seconds more than the piece (measured 2026-12-20): a fresh state
    given one piece alone would work one step late from then on."""
    recognizer = ScriptedRecognizer([("", 0.0, 0.0, False), ("", 0.0, 0.0, True), ("はい", 0.1, 0.5, False)])
    spec = load_model_spec("nemotron-3.5-asr-streaming-0.6b-560ms")
    engine = SherpaTransducerEngine(spec, Path("unused"), PC_AUDIO, recognizer=recognizer, language="ja")
    audio = np.arange(8960 * 3 + 1760, dtype=np.float32)  # each sample marked by its place
    engine.accept(audio[: 8960 + 1760])  # the first step: a piece and the lead
    engine.accept(audio[8960 + 1760 : 8960 * 2 + 1760])  # nothing heard: a fresh state
    (event,) = engine.accept(audio[8960 * 2 + 1760 :])
    assert np.concatenate(recognizer.streams[1].fed).tolist() == audio[8960:].tolist()  # the lead, the piece, the next
    assert event.start == pytest.approx(0.56 + 0.1)
