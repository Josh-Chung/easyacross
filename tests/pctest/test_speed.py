"""Real-time factor and lag, fed at the live pace (RE4, RE7)."""

import time

import numpy as np
import pytest

from realtime_subtitles.pctest import speed

CHUNK = 0.48
TEN_CHUNKS = np.zeros(int(16000 * CHUNK) * 10, dtype=np.float32)  # 4.8 s


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class StubEngine:
    """Each chunk costs a known time on the fake clock."""

    def __init__(self, clock, cost):
        self.clock, self.cost = clock, cost

    def accept(self, samples):
        self.clock.now += self.cost
        return []

    def finish(self):
        self.clock.now += 5  # flushing the end is not part of the live cost
        return []


def run(cost, paced):
    clock = FakeClock()
    _, result = speed.run_stream(StubEngine(clock, cost), TEN_CHUNKS, CHUNK, paced=paced, clock=clock, sleep=clock.sleep)
    return clock, result


def test_the_real_time_factor_is_busy_time_over_audio_time():
    _, result = run(cost=0.12, paced=False)
    assert result.audio_seconds == pytest.approx(4.8)
    assert result.real_time_factor == pytest.approx(0.25)


def test_paced_feeding_takes_as_long_as_the_audio_and_lags_by_one_chunk_cost():
    clock, result = run(cost=0.12, paced=True)
    assert result.real_time_factor == pytest.approx(0.25)
    assert result.max_lag_seconds == pytest.approx(0.12)
    assert clock.now == pytest.approx(4.8 + 0.12 + 5)


def test_a_recognizer_slower_than_real_time_shows_a_growing_lag():
    _, result = run(cost=0.6, paced=True)
    assert result.real_time_factor == pytest.approx(1.25)
    assert result.max_lag_seconds == pytest.approx(0.6 + 9 * 0.12)


class SleepyEngine:
    """Really sleeps, so two of them only finish early if they run side by side."""

    def __init__(self, tag):
        self.tag = tag

    def accept(self, samples):
        time.sleep(0.2)
        return []

    def finish(self):
        return [self.tag]


def test_two_streams_run_side_by_side_and_keep_their_order():
    two_chunks = TEN_CHUNKS[: int(16000 * CHUNK) * 2]
    started = time.perf_counter()
    results = speed.run_streams([(SleepyEngine("pc"), two_chunks), (SleepyEngine("mic"), two_chunks)], CHUNK, paced=False)
    assert time.perf_counter() - started < 0.7  # one after the other would take 0.8 s
    assert [events for events, _ in results] == [["pc"], ["mic"]]


def test_cpu_load_is_a_share_of_the_whole_machine():
    assert speed.cpu_percent(process_seconds=8.0, wall_seconds=4.0, cores=8) == pytest.approx(25.0)


def test_peak_memory_counts_memory_really_in_use():
    block = np.ones(64 * 2**20, dtype=np.uint8)  # written to, so really in memory
    assert speed.peak_memory_bytes() >= block.nbytes


def test_streams_of_two_models_are_each_fed_in_their_own_chunks():
    """Issue #2: one source on each model, 480 and 560 ms at a time."""
    sizes = {}

    class Sizes:
        def __init__(self, name):
            self.name = name

        def accept(self, samples):
            sizes.setdefault(self.name, set()).add(len(samples))
            return []

        def finish(self):
            return []

    audio = np.zeros(7680 * 8960 // 1280, np.float32)  # a whole number of both
    speed.run_streams([(Sizes("small"), audio), (Sizes("many"), audio)], [speed.Feed(0.48), speed.Feed(0.56)], paced=False)
    assert sizes == {"small": {7680}, "many": {8960}}


def test_a_stream_can_start_later_than_the_other_so_the_two_do_not_work_at_the_same_moment():
    """Both sources on the new model at once took 0.50-0.60 s a second of audio each; half a piece apart, 0.35 (2026-12-20)."""
    began = {}

    class First:
        def __init__(self, name):
            self.name = name

        def accept(self, samples):
            began.setdefault(self.name, time.perf_counter())
            return []

        def finish(self):
            return []

    audio = np.zeros(1600, np.float32)
    speed.run_streams([(First("pc"), audio), (First("mic"), audio)], [speed.Feed(0.1), speed.Feed(0.1, start_after=0.5)])
    assert began["mic"] - began["pc"] > 0.3  # no upper bound: a busy PC wakes a thread late


def test_a_model_with_a_lead_gets_a_longer_first_step_and_then_its_own_pieces():
    """The new model starts a piece once it has 110 ms more: the longer first step lets each later one finish a piece."""
    steps = []

    class Steps:
        def accept(self, samples):
            steps.append(len(samples))
            return []

        def finish(self):
            return []

    clock = FakeClock()
    speed.run_stream(Steps(), np.zeros(8960 * 3 + 1760, np.float32), 0.56, clock=clock, sleep=clock.sleep, lead_seconds=0.11)
    assert steps == [10720, 8960, 8960] and clock.now == pytest.approx(1.79)
