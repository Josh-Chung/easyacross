"""Re-reading with the real models, loaded as the app loads them (issue #2, docs/more-languages-prd.md F5).

They load models: run them only while the app is stopped. Each skips when its model, its voice detector or its
FLEURS test sentences are not in the data folder.
"""

import threading
from itertools import count

import numpy as np
import pytest

from measure_languages import FOLDERS, clips_from
from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.pctest.scoring import score
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import FINAL, PARTIAL, PC_AUDIO
from realtime_subtitles.recognition.rereading import PIECE_SECONDS
from realtime_subtitles.recognition.sherpa_engine import EngineMaker

RATE = 16000
READING_SECONDS = 0.4
PIECE = round(PIECE_SECONDS * RATE)
GAP = np.zeros(int(1.5 * RATE), np.float32)  # a pause between two sentences


def clips_or_skip(code: str, count: int):
    spec, _ = models.for_spoken(code)
    if any(models.check_files(one, models.model_dir(one)) for one in models.with_helpers(spec)):
        pytest.skip(f"{spec.key} or its voice detector is not in the data folder")
    folder = data_root() / "test-sets" / "fleurs" / FOLDERS[code]
    if not (folder / "test.tsv").is_file():
        pytest.skip(f"the FLEURS sentences for {code} are not in the data folder")
    return spec, clips_from(folder, count)


def heard(engine, sound: np.ndarray) -> list:
    """The engine re-reads less often the longer a reading takes. Each takes 0.4 s by this clock, about what it takes
    on Josh's PC, so a busy PC hears the same words (French: 17% errors quiet, 13-23% busy, 2026-12-27)."""
    ticks = count()
    engine._clock = lambda: next(ticks) * READING_SECONDS
    events = []
    for i in range(0, sound.size, PIECE):
        events += engine.accept(sound[i : i + PIECE])
    return events + engine.finish()


@pytest.fixture(scope="module", params=["ja", "fr"])
def loaded(request):
    spec, clips = clips_or_skip(request.param, 4)
    return request.param, EngineMaker(spec.key, 2, language=request.param), clips


def test_a_re_read_model_shows_words_while_people_speak_and_hears_them_well(loaded):
    code, maker, clips = loaded
    sound = np.concatenate([part for clip in clips for part in (clip.samples, GAP)])
    events = heard(maker(PC_AUDIO, code), sound)
    kinds = [event.kind for event in events if event.text]
    assert PARTIAL in kinds and kinds.index(PARTIAL) < kinds.index(FINAL)  # words show before a line closes
    assert all(event.spoken == code and event.source == PC_AUDIO for event in events)
    lines = " ".join(event.text for event in events if event.kind == FINAL)
    total = score(" ".join(clip.reference for clip in clips), lines)
    assert total.rate < 0.2, f"{code}: {100 * total.rate:.1f}% errors"


def test_a_quiet_speaker_is_heard_after_a_loud_one(loaded):
    """The detector heard nothing of a quiet sentence after a loud one, so no word of it was read (2026-12-25)."""
    code, maker, clips = loaded
    loud = clips[0].samples * (0.9 / np.abs(clips[0].samples).max())
    quiet = clips[1].samples * (0.03 / np.abs(clips[1].samples).max())
    events = heard(maker(PC_AUDIO, code), np.concatenate([loud, GAP, quiet, GAP]))
    lines = " ".join(event.text for event in events if event.kind == FINAL)
    assert score(f"{clips[0].reference} {clips[1].reference}", lines).rate < 0.2


def test_faint_noise_shows_no_words(loaded):
    code, maker, _ = loaded
    noise = np.random.default_rng(2).normal(0, 0.001, 20 * RATE).astype(np.float32)
    assert [event.text for event in heard(maker(PC_AUDIO, code), noise) if event.text] == []


def test_both_sources_can_read_with_one_loaded_model_at_the_same_time(loaded):
    """The app loads a model once for both sources (EngineMaker): two readings at once read as each does alone."""
    code, maker, clips = loaded

    def read(sound: np.ndarray) -> str:
        stream = maker.recognizer.create_stream()
        stream.accept_waveform(RATE, sound)
        maker.recognizer.decode_stream(stream)
        return stream.result.text

    alone = [read(clip.samples) for clip in clips]
    together: dict[int, list[str]] = {}

    def listen(slot: int) -> None:
        together[slot] = [read(clip.samples) for clip in clips for _ in range(2)]

    threads = [threading.Thread(target=listen, args=(slot,)) for slot in (0, 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(300)
    twice = [text for text in alone for _ in range(2)]
    assert together == {0: twice, 1: twice} and all(alone)
