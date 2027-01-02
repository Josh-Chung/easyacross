"""The model list is configuration, read from models.toml (RE1, RE5)."""

import hashlib
import re
from dataclasses import replace

import pytest

from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.infra.settings import save_setting
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH


def test_the_default_model_is_the_small_x_asr_with_its_four_files():
    """Issue #2 (Josh, 2026-12-20): beside the model of many languages, only the small one fits the memory limit."""
    spec = models.load_model_spec()
    assert spec.key == "x-asr-zh-en-480ms-int8" and spec.replaces == "x-asr-zh-en-480ms"
    assert spec.license == "Apache-2.0"
    assert sorted(file.role for file in spec.files) == ["decoder", "encoder", "joiner", "tokens"]


def test_every_file_of_every_model_is_pinned_with_its_size_and_sha256():
    for key in models.model_keys():
        for file in models.load_model_spec(key).files:
            assert file.size > 0, (key, file.local_name)
            assert re.fullmatch(r"[0-9a-f]{64}", file.sha256), (key, file.local_name)


def test_the_pc_test_shortlist_is_the_default_then_the_three_re3_candidates():
    assert models.shortlist() == ["x-asr-zh-en-480ms-int8", "x-asr-zh-en-480ms", "zipformer-bilingual-zh-en-2023-02-20", "sense-voice-small-2024-07-17"]


def test_candidates_name_the_helper_models_they_need():
    zipformer = models.load_model_spec("zipformer-bilingual-zh-en-2023-02-20")
    sense_voice = models.load_model_spec("sense-voice-small-2024-07-17")
    assert (zipformer.kind, zipformer.punctuation) == ("transducer", "ct-transformer-punct-zh-en-int8")
    assert (sense_voice.kind, sense_voice.vad) == ("sense_voice", "silero-vad")
    assert models.load_model_spec("silero-vad").kind == "vad"
    assert models.load_model_spec("ct-transformer-punct-zh-en-int8").kind == "punctuation"


def test_the_two_models_for_more_languages_are_listed_with_what_each_needs():
    """Issue #2: the small X-ASR and the model of many languages."""
    small = models.load_model_spec("x-asr-zh-en-480ms-int8")
    many = models.load_model_spec("nemotron-3.5-asr-streaming-0.6b-560ms")
    assert (small.kind, small.license, small.chunk_seconds, small.blank_penalty) == ("transducer", "Apache-2.0", 0.48, 0.0)
    assert (many.kind, many.license, many.chunk_seconds, many.blank_penalty) == ("transducer", "OpenMDW-1.1", 0.56, 2.0)
    assert small.languages == () and len(many.languages) == 15
    assert (small.lead_seconds, many.lead_seconds) == (0.0, 0.11)
    assert {"en", "ja", "ko", "fr"} < set(many.languages) and "zh" not in many.languages  # Chinese stays with X-ASR


@pytest.mark.parametrize("spoken, model, told", [
    (EN_ZH, "x-asr-zh-en-480ms-int8", ""),  # it takes no language: it hears both, also mixed
    (DETECT, "nemotron-3.5-asr-streaming-0.6b-560ms", DETECT),
    ("ar", "nemotron-3.5-asr-streaming-0.6b-560ms", "ar"),  # no whole-sentence model hears it yet
    ("ja", "sense-voice-small-2024-07-17", "ja"),  # re-read (Josh, 2026-12-25, PRD F5)
    ("ko", "sense-voice-small-2024-07-17", "ko"),
    ("en", "nemotron-3.5-asr-streaming-0.6b-560ms", "en"),  # English alone: re-reading gains under 3 points (RE4)
    ("fr", "parakeet-tdt-0.6b-v3-int8", "fr")])
def test_the_spoken_language_picks_the_model_and_what_it_is_told(spoken, model, told):
    spec, language = models.for_spoken(spoken)
    assert (spec.key, language) == (model, told)


def test_a_language_the_model_does_not_know_is_refused_by_name():
    with pytest.raises(ValueError, match="zu"):
        models.for_spoken("zu")


def test_the_other_models_keep_their_480_ms_chunks_and_no_blank_penalty():
    spec = models.load_model_spec()
    assert (spec.chunk_seconds, spec.blank_penalty, spec.languages) == (0.48, 0.0, ())


def test_an_unknown_model_is_refused_by_name():
    with pytest.raises(KeyError, match="no-such-model"):
        models.load_model_spec("no-such-model")


def test_model_files_are_found_in_the_users_models_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("RTS_DATA_DIR", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    assert models.model_dir(models.load_model_spec()) == tmp_path / "RealtimeSubtitles" / "models" / "x-asr-zh-en-480ms-int8"


def test_model_files_follow_the_data_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    assert models.model_dir(models.load_model_spec()) == tmp_path / "models" / "x-asr-zh-en-480ms-int8"


def test_the_folder_chosen_in_the_settings_holds_the_models_and_nothing_else_moves(monkeypatch, tmp_path):
    """Issue #2, PRD F14: every caller asks model_dir, so Test my PC's own process and the tools follow it too."""
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))
    save_setting("speech_models", "folder", str(tmp_path / "fast drive"))
    assert models.model_dir(models.load_model_spec()) == tmp_path / "fast drive" / "x-asr-zh-en-480ms-int8"
    assert data_root() == tmp_path / "data"
    save_setting("speech_models", "folder", "")
    assert models.models_root() == models.default_root() == tmp_path / "data" / "models"


def tiny_model(folder):
    """The default model's entry with four 3-byte files, pinned like the real ones."""
    files = []
    for role in ("encoder", "decoder", "joiner", "tokens"):
        data = role[:3].encode()
        (folder / f"{role}.bin").write_bytes(data)
        files.append(models.ModelFile(role, f"remote/{role}", f"{role}.bin", len(data), hashlib.sha256(data).hexdigest()))
    return replace(models.load_model_spec(), files=tuple(files))


def test_intact_model_files_pass_their_check(tmp_path):
    assert models.check_files(tiny_model(tmp_path), tmp_path) == []


def test_a_model_file_with_one_byte_changed_is_refused(tmp_path):
    spec = tiny_model(tmp_path)
    (tmp_path / "encoder.bin").write_bytes(b"enX")
    assert models.check_files(spec, tmp_path) == ["encoder.bin: SHA-256 does not match its pin"]


def test_a_missing_or_cut_short_file_is_named(tmp_path):
    spec = tiny_model(tmp_path)
    (tmp_path / "decoder.bin").unlink()
    (tmp_path / "joiner.bin").write_bytes(b"jo")
    assert models.check_files(spec, tmp_path) == ["decoder.bin: missing", "joiner.bin: 2 bytes, expected 3"]


def test_a_hugging_face_model_downloads_file_by_file_at_its_pinned_revision():
    spec = models.load_model_spec("x-asr-zh-en-480ms")
    files = models.download_files(spec)
    assert [file.name for file in files] == [file.local_name for file in spec.files]
    assert files[0].url == ("https://huggingface.co/GilgameshWind/X-ASR-zh-en/resolve/"
                            "689ff18c584d29910da37b6fe904db0c1489c9d1/deployment/models/chunk-480ms-model/encoder-480ms.onnx")
    assert [(file.size, file.sha256) for file in files] == [(file.size, file.sha256) for file in spec.files]


def test_a_model_published_as_a_single_release_file_downloads_from_that_file():
    (file,) = models.download_files(models.load_model_spec("silero-vad"))
    assert file.url == "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"


def test_a_model_in_a_release_archive_downloads_as_that_archive_and_says_what_is_in_it():
    spec = models.load_model_spec("x-asr-zh-en-480ms-int8")
    (archive,) = models.download_files(spec)
    assert (archive.url, archive.size) == (spec.source, 133895136) and archive.name.endswith(".tar.bz2")
    assert archive.sha256 == "fa5f63d618e5a01526e275a358bb7772e403f84808a4769fba52cffd8160bf74"
    inside = models.archived_files(spec)
    assert [file.name for file in inside.values()] == ["encoder.int8.onnx", "decoder.onnx", "joiner.int8.onnx", "tokens.txt"]
    assert all(path.endswith("/" + file.name) for path, file in inside.items())
    assert models.archived_files(models.load_model_spec("x-asr-zh-en-480ms")) == {}


def test_an_archive_without_a_pinned_size_is_refused_by_name_rather_than_fetched_wrongly():
    with pytest.raises(ValueError, match="archive"):
        models.download_files(models.load_model_spec("ct-transformer-punct-zh-en-int8"))


def test_every_language_a_model_re_reads_is_one_the_app_offers_and_each_has_its_voice_detector():
    data = models._model_list()["reading"]
    assert set(data) == {"sense-voice-small-2024-07-17", "parakeet-tdt-0.6b-v3-int8"}
    for key, languages in data.items():
        spec = models.load_model_spec(key)
        assert set(languages) <= set(models.spoken_languages()) and spec.kind in ("sense_voice", "offline_transducer")
        assert [helper.key for helper in models.with_helpers(spec)] == [key, "silero-vad"]
    parakeet = models.load_model_spec("parakeet-tdt-0.6b-v3-int8")
    assert (parakeet.license, parakeet.model_type, parakeet.read_every, parakeet.cut_after, parakeet.archive_size) == (
        "CC-BY-4.0", "nemo_transducer", 1.0, 7.0, 488343609)


def test_the_app_s_models_are_each_listed_once_with_their_helper():
    assert [spec.key for spec in models.app_models()] == [
        "x-asr-zh-en-480ms-int8", "sense-voice-small-2024-07-17", "silero-vad", "parakeet-tdt-0.6b-v3-int8",
        "nemotron-3.5-asr-streaming-0.6b-560ms", "pp-ocrv6-tiny-det", "pp-ocrv6-small-rec", "kokoro-multi-lang-v1_0"]
    assert [spec.kind for spec in models.screen_models()] == ["text_finder", "text_reader"]
