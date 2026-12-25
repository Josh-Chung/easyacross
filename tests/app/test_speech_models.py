"""The app's speech models: each loaded when a source needs it, and kept while one does (issue #2, PRD F5)."""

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
SENSE, PARAKEET = "sense-voice-small-2024-07-17", "parakeet-tdt-0.6b-v3-int8"


class Loads:
    """Stands in for EngineMaker: what was loaded, and how many loaded models were alive as each load began."""

    def __init__(self):
        self.made, self.alive, self.busy, self.most_at_once = [], weakref.WeakSet(), 0, 0
        self.told = []
        self.go = threading.Event()
        self.go.set()

    def __call__(self, key, num_threads, line_closing_silence, language):
        self.made.append((key, num_threads, line_closing_silence, len(self.alive)))
        self.busy += 1
        self.most_at_once = max(self.most_at_once, self.busy)
        self.told.append((key, language))
        self.go.wait(5)
        self.busy -= 1
        maker = Maker(key)
        self.alive.add(maker)
        return maker


class Recognizer:
    """What takes a model's memory; an engine at work holds it too."""


class Maker:
    def __init__(self, key):
        self.key, self.recognizer = key, Recognizer()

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
    asked = [(PC_AUDIO, "ja"), (MICROPHONE, EN_ZH), (MICROPHONE, DETECT), (MICROPHONE, "ko"), (PC_AUDIO, "fr")]
    assert [speech.engine(*one).result(2) for one in asked] == [(SENSE, PC_AUDIO, "ja"), (SMALL, MICROPHONE, ""),
                                                        (MANY, MICROPHONE, DETECT), (SENSE, MICROPHONE, "ko"),
                                                        (PARAKEET, PC_AUDIO, "fr")]
    assert sorted(key for key, *_ in loads.made) == sorted([SENSE, SENSE, SMALL, MANY, PARAKEET])
    assert [one for one in loads.told if one[1]] == [(SENSE, "ja"), (SENSE, "ko")]  # it hears one language a copy


def test_two_sources_that_speak_alike_share_one_copy(loads):
    speech = ready()
    for source in (PC_AUDIO, MICROPHONE):
        speech.engine(source, "ko").result(2)
    assert loads.told == [(SENSE, "ko")]


def test_asking_for_an_engine_never_waits_and_one_model_loads_at_a_time(loads):
    loads.go.clear()
    speech, began = ready(), time.monotonic()
    first, second = speech.engine(PC_AUDIO, "ja"), speech.engine(MICROPHONE, EN_ZH)
    assert time.monotonic() - began < 0.5 and not first.done() and not second.done()
    loads.go.set()
    first.result(2), second.result(2)
    assert loads.most_at_once == 1


def test_a_model_no_source_uses_any_more_goes_before_the_next_one_loads(loads):
    speech = ready()
    for source, spoken in ((PC_AUDIO, "ja"), (MICROPHONE, EN_ZH), (PC_AUDIO, "fr"), (MICROPHONE, "de"), (PC_AUDIO, "ja")):
        speech.engine(source, spoken).result(2)
    # how many other models were there as each began: never more than the other source's one
    assert [(key, alive) for key, _, _, alive in loads.made] == [(SENSE, 0), (SMALL, 1), (PARAKEET, 1), (SENSE, 1)]


def test_the_next_model_waits_for_the_engine_that_still_holds_the_last_one(loads):
    speech = ready()
    speech.engine(PC_AUDIO, "ja").result(2)
    at_work = speech._makers[SENSE, "ja"].result().recognizer  # a stream is closing its last line with it
    engine = speech.engine(PC_AUDIO, "fr")
    time.sleep(0.3)
    assert [key for key, *_ in loads.made] == [SENSE] and not engine.done()
    del at_work
    assert engine.result(2)[0] == PARAKEET


def test_a_model_that_never_goes_holds_up_the_next_one_only_for_a_while(loads, monkeypatch):
    monkeypatch.setattr(speech_models, "GONE_SECONDS", 0.2)
    speech = ready()
    speech.engine(PC_AUDIO, "ja").result(2)
    stuck = speech._makers[SENSE, "ja"].result().recognizer
    assert speech.engine(PC_AUDIO, "fr").result(2)[0] == PARAKEET and stuck


def test_a_model_nobody_wants_by_its_turn_is_not_loaded(loads):
    loads.go.clear()
    speech = ready()
    first = speech.engine(PC_AUDIO, "ja")
    speech.engine(MICROPHONE, DETECT)  # waits for its turn
    last = speech.engine(MICROPHONE, EN_ZH)  # the user changed their mind
    loads.go.set()
    assert first.result(2)[0] == SENSE and last.result(2)[0] == SMALL
    assert MANY not in [key for key, *_ in loads.made]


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
    assert SpeechModels().missing("ar").spec.key == MANY
    found = SpeechModels().missing("ko")  # a re-read model: its voice detector is looked for too
    assert found.spec.key == SENSE and found.failing == {"model.int8.onnx", "tokens.txt", "silero_vad.onnx"}


def test_a_loaded_model_is_never_looked_for_on_the_disk(loads, monkeypatch, tmp_path):
    """The data folder may be on a sleeping drive, and this is asked on the window's thread."""
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    speech = ready()
    speech.engine(PC_AUDIO, "ja").result(2)
    assert speech.missing("ja") is None and speech.missing(EN_ZH) is not None


def test_the_loaded_model_closes_lines_after_the_silence_the_app_asks_for():
    # A value other than sherpa-onnx's own 1.2 s shows the app's number is the one in force.
    spec = models.load_model_spec()
    if models.check_files(spec, models.model_dir(spec)):
        pytest.skip("the chosen model is not in the data folder")
    engine = ready(1, 0.9).engine(PC_AUDIO, EN_ZH).result(60)
    assert round(engine.recognizer.config.endpoint_config.rule2.min_trailing_silence, 3) == 0.9


def test_a_re_read_model_whose_voice_detector_fails_its_check_is_not_loaded(loads, monkeypatch):
    failed = []
    monkeypatch.setattr(speech_models.models, "check_files",
                        lambda spec, folder: ["silero_vad.onnx: wrong checksum"] if spec.key == "silero-vad" else [])
    engine = ready(on_unusable=failed.append).engine(PC_AUDIO, "ja")
    with pytest.raises(ModelNotReady):
        engine.result(2)
    assert loads.made == [] and failed[0].spec.key == SENSE and failed[0].failing == {"silero_vad.onnx"}
