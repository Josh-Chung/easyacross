"""The natural voice's holder: ready or not, loaded late, let go of, rested, deleted (docs/natural-voice.md F2, F3, F5)."""

import threading
import time

import pytest

from realtime_subtitles.app import natural_voice
from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.app.natural_voice import NOT_DOWNLOADED, READY, TOO_SLOW, NaturalEnglish
from realtime_subtitles.recognition import models


class Voice:
    def sounds(self, sentence, spell_unknown):
        return sentence


@pytest.fixture
def here(monkeypatch):
    monkeypatch.setattr(models, "quick_check", lambda spec, folder: [])


def test_it_reads_english_only_when_on_and_downloaded(here):
    natural = NaturalEnglish(True, Voice)
    assert natural.reads("Hello", "en") and natural.reads("Hello", "en-GB") and natural.state() == READY
    assert not natural.reads("我们先 review", "en") and not natural.reads("Bonjour", "fr")
    natural.on = False
    assert not natural.reads("Hello", "en")


def test_not_downloaded(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "model_dir", lambda spec: tmp_path)
    natural = NaturalEnglish(True)
    assert natural.state() == NOT_DOWNLOADED and not natural.reads("Hello", "en")
    assert natural.missing().spec.kind == "voice" and len(natural.missing().failing) == 5


def test_loaded_once_at_the_first_reading_and_let_go_of_when_idle(here):
    loads = []
    natural = NaturalEnglish(True, lambda: loads.append(1) or Voice(), keep_for=0.1)
    assert loads == []
    natural.sounds("a", False), natural.sounds("b", False)
    assert loads == [1]
    time.sleep(0.4)
    assert natural._voice is None
    natural.sounds("c", False)
    assert loads == [1, 1]
    natural.close()


def test_it_loads_when_a_click_is_near_and_only_for_what_it_reads(here):
    loads, loaded = [], threading.Event()
    natural = NaturalEnglish(True, lambda: loads.append(1) or loaded.set() or Voice())
    natural.prepare("你好", "zh-Hans"), natural.prepare("Bonjour", "fr")
    natural.on = False
    natural.prepare("Hello", "en")
    assert not loaded.wait(0.1)
    natural.on = True
    natural.prepare("Hello", "en"), natural.prepare("Hello", "en")
    assert loaded.wait(5) and natural.sounds("a", False) == "a" and loads == [1]
    natural.close()


def test_a_damaged_file_is_not_tried_at_every_reading_and_is_named_for_the_download(here, tmp_path):
    def load():
        raise ModelNotReady(models.voice_model(), tmp_path, ["model.onnx: wrong"])

    natural = NaturalEnglish(True, load)
    with pytest.raises(ModelNotReady):
        natural.sounds("a", False)
    assert natural.state() == NOT_DOWNLOADED and natural.missing().failing == {"model.onnx"} and not natural.reads("Hi", "en")
    natural.downloaded()
    assert natural.state() == READY
    natural.close()


def test_after_three_readings_in_a_row_it_could_not_keep_up_with_it_rests(here):
    natural = NaturalEnglish(True, Voice)
    for well in (False, False, True, False, False):  # one it kept up with clears the two before
        natural.kept_up(well)
    assert natural.reads("Hi", "en")
    natural.kept_up(False)
    assert natural.state() == TOO_SLOW and not natural.reads("Hi", "en")


def test_after_its_rest_it_reads_again_until_one_more_is_too_slow(here, monkeypatch):
    monkeypatch.setattr(natural_voice, "REST_SECONDS", 0.05)
    natural = NaturalEnglish(True, Voice)
    for _ in range(3):
        natural.kept_up(False)
    assert natural.state() == TOO_SLOW
    time.sleep(0.1)
    assert natural.reads("Hi", "en")
    natural.kept_up(False)
    assert natural.state() == TOO_SLOW


def test_slow_readings_beside_a_session_do_not_count(here):
    natural = NaturalEnglish(True, Voice)
    natural.in_session = lambda: True
    for _ in range(5):
        natural.kept_up(False)
    assert natural.state() == READY


def test_deleting_takes_only_its_own_files(tmp_path, monkeypatch):
    folder = tmp_path / "voice"
    folder.mkdir()
    monkeypatch.setattr(models, "model_dir", lambda spec: folder)
    for name in ("model.onnx", "voices.bin", "LICENSE", "mine.txt"):
        (folder / name).write_text("x")
    natural = NaturalEnglish(True, Voice)
    assert natural.delete() and [path.name for path in folder.iterdir()] == ["mine.txt"]


def test_loading_checks_every_file_first(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "model_dir", lambda spec: tmp_path)
    with pytest.raises(ModelNotReady):
        natural_voice.load_voice()
