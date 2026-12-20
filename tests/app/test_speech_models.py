"""The app's speech models: each loaded when a source first needs it, then kept (issue #2, PRD F5)."""

import threading
import time
import weakref

import pytest

from realtime_subtitles.app import speech_models
from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.app.speech_models import SpeechModels
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO

SMALL, MANY = "x-asr-zh-en-480ms-int8", "nemotron-3.5-asr-streaming-0.6b-560ms"


class Loads:
    """Stands in for EngineMaker: what was loaded, and how many loaded models were alive as each load began."""

    def __init__(self):
        self.made, self.alive, self.busy, self.most_at_once = [], weakref.WeakSet(), 0, 0
        self.go = threading.Event()
        self.go.set()

    def __call__(self, key, num_threads, line_closing_silence):
        self.made.append((key, num_threads, line_closing_silence, len(self.alive)))
        self.busy += 1
        self.most_at_once = max(self.most_at_once, self.busy)
        self.go.wait(5)
        self.busy -= 1
        maker = Maker(key)
        self.alive.add(maker)
        return maker


class Maker:
    def __init__(self, key):
        self.key = key

    def __call__(self, source, language=""):
        return (self.key, source, language)


@pytest.fixture
def loads(monkeypatch):
    stand_in = Loads()
    monkeypatch.setattr(speech_models, "EngineMaker", stand_in)
    monkeypatch.setattr(speech_models.models, "check_files", lambda spec, folder: [])
    return stand_in


def ready(threads=2, silence=1.2, **options) -> SpeechModels:
    speech = SpeechModels(**options)
    speech.use(threads, silence)
    return speech


def test_each_source_s_engine_comes_from_the_model_for_what_it_speaks(loads):
    speech = ready()
    assert loads.made == []  # nothing is loaded before it is needed
    engines = [speech.engine(PC_AUDIO, "ja"), speech.engine(MICROPHONE, EN_ZH), speech.engine(MICROPHONE, DETECT)]
    assert [engine.result(2) for engine in engines] == [(MANY, PC_AUDIO, "ja"), (SMALL, MICROPHONE, ""),
                                                        (MANY, MICROPHONE, DETECT)]
    assert sorted(key for key, *_ in loads.made) == sorted([MANY, SMALL])  # each loaded once, then shared


def test_asking_for_an_engine_never_waits_and_one_model_loads_at_a_time(loads):
    loads.go.clear()
    speech, began = ready(), time.monotonic()
    first, second = speech.engine(PC_AUDIO, "ja"), speech.engine(MICROPHONE, EN_ZH)
    assert time.monotonic() - began < 0.5 and not first.done() and not second.done()
    loads.go.set()
    first.result(2), second.result(2)
    assert loads.most_at_once == 1


def test_other_threads_or_line_closing_silence_load_the_models_again_the_old_ones_gone_first(loads):
    # Settings Contract rows 18 and 19: read when a session starts, fixed when a model loads.
    speech = ready(2, 1.2)
    speech.engine(PC_AUDIO, EN_ZH).result(2)
    speech.use(2, 1.2)  # the next session, nothing changed: the loaded model is kept
    speech.engine(PC_AUDIO, EN_ZH).result(2)
    speech.use(1, 1.2)
    speech.engine(PC_AUDIO, EN_ZH).result(2)
    speech.use(1, 0.9)
    speech.engine(PC_AUDIO, EN_ZH).result(2)
    assert loads.made == [(SMALL, 2, 1.2, 0), (SMALL, 1, 1.2, 0), (SMALL, 1, 0.9, 0)]


def test_a_file_the_full_check_finds_wrong_is_reported_and_the_next_start_tries_again(loads, monkeypatch, tmp_path):
    wrong = ["joiner.int8.onnx: SHA-256 does not match its pin"]
    monkeypatch.setattr(speech_models.models, "check_files", lambda spec, folder: list(wrong))
    reported = []
    speech = ready(on_unusable=reported.append)
    with pytest.raises(ModelNotReady):
        speech.engine(PC_AUDIO, EN_ZH).result(2)
    (found,) = reported
    assert found.failing == {"joiner.int8.onnx"} and found.spec.key == SMALL and loads.made == []
    wrong.clear()  # downloaded again
    assert speech.engine(PC_AUDIO, EN_ZH).result(2) == (SMALL, PC_AUDIO, "")


def test_a_model_that_is_not_on_this_pc_is_found_at_once_by_its_files(monkeypatch, tmp_path):
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    found = SpeechModels().missing(EN_ZH)
    assert isinstance(found, FileNotFoundError) and "speech model" in str(found) and found.spec.key == SMALL
    assert found.failing == {"encoder.int8.onnx", "decoder.onnx", "joiner.int8.onnx", "tokens.txt"}
    assert SpeechModels().missing("ko").spec.key == MANY


def test_a_loaded_model_is_never_looked_for_on_the_disk(loads, monkeypatch, tmp_path):
    """The data folder may be on a sleeping drive, and this is asked on the window's thread."""
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    speech = ready()
    speech.engine(PC_AUDIO, "ja").result(2)
    assert speech.missing("ko") is None and speech.missing(EN_ZH) is not None


def test_the_loaded_model_closes_lines_after_the_silence_the_app_asks_for():
    # A value other than sherpa-onnx's own 1.2 s shows the app's number is the one in force.
    spec = models.load_model_spec()
    if models.check_files(spec, models.model_dir(spec)):
        pytest.skip("the chosen model is not in the data folder")
    engine = ready(1, 0.9).engine(PC_AUDIO, EN_ZH).result(60)
    assert round(engine.recognizer.config.endpoint_config.rule2.min_trailing_silence, 3) == 0.9
