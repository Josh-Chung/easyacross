"""Real-time factor, measured the way the live pipeline feeds audio (RE4, RE7).

The real-time factor is the time the recognizer spends working divided by the
length of the audio: 0.25 means one second of speech takes 0.25 s to
recognize. Fed at the live pace, each chunk arrives only when it would have
been fully captured, so the laptop sees the same load as in a real session,
idle gaps included. The lag is how long after a chunk was captured its
recognition finished; a lag that keeps growing means the stream is falling
behind (RE7).
"""

import ctypes
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass

import numpy as np

from realtime_subtitles.audio.convert import RECOGNIZER_RATE
from realtime_subtitles.recognition.engine import Engine, RecognitionEvent


@dataclass(frozen=True)
class Feed:
    """How one stream is fed, in seconds: the model's piece, its lead, and how long after the first stream it starts."""

    chunk_seconds: float
    lead_seconds: float = 0.0
    start_after: float = 0.0


@dataclass(frozen=True)
class SpeedResult:
    audio_seconds: float
    busy_seconds: float
    max_lag_seconds: float

    @property
    def real_time_factor(self) -> float:
        return self.busy_seconds / self.audio_seconds


def run_stream(
    engine: Engine,
    samples: np.ndarray,
    chunk_seconds: float,
    paced: bool = True,
    clock=time.perf_counter,
    sleep=time.sleep,
    lead_seconds: float = 0.0,
) -> tuple[list[RecognitionEvent], SpeedResult]:
    """Feed 16 kHz samples in chunks, the first one longer by the model's lead; return the events and the speed.

    The final flush (engine.finish) is left out of the timing: a live session
    flushes once, at Stop.
    """
    chunk = int(RECOGNIZER_RATE * chunk_seconds)
    events: list[RecognitionEvent] = []
    busy = max_lag = 0.0
    start = clock()
    first = chunk + round(RECOGNIZER_RATE * lead_seconds)
    for offset in (0, *range(first, len(samples), chunk)):
        piece = samples[offset : offset + (chunk if offset else first)]
        captured = start + (offset + len(piece)) / RECOGNIZER_RATE
        if paced and (wait := captured - clock()) > 0:
            sleep(wait)
        began = clock()
        events += engine.accept(piece)
        done = clock()
        busy += done - began
        max_lag = max(max_lag, done - captured)
    events += engine.finish()
    return events, SpeedResult(len(samples) / RECOGNIZER_RATE, busy, max_lag)


def run_streams(jobs: list[tuple[Engine, np.ndarray]], feed: float | list[Feed], paced: bool = True):
    """Run several streams side by side, one thread each, as the app does (D1).

    feed is one chunk size in seconds for all, or a Feed for each job, for streams of two models. At the
    live pace a later start keeps two streams of one large model from working at the same moment.

    Results come back in the order of the jobs; an error in any stream is
    raised once all have stopped.
    """
    results: list = [None] * len(jobs)
    errors: list[BaseException] = []
    feeds = feed if isinstance(feed, list) else [Feed(feed)] * len(jobs)

    def work(index: int, engine: Engine, samples: np.ndarray) -> None:
        try:
            if paced and feeds[index].start_after:
                time.sleep(feeds[index].start_after)
            results[index] = run_stream(engine, samples, feeds[index].chunk_seconds, paced, lead_seconds=feeds[index].lead_seconds)
        except Exception as error:  # re-raised below, on the caller's thread
            errors.append(error)

    threads = [threading.Thread(target=work, args=(index, *job)) for index, job in enumerate(jobs)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if errors:
        raise errors[0]
    return results


def cpu_percent(process_seconds: float, wall_seconds: float, cores: int) -> float:
    """CPU time as a share of all cores, as Task Manager shows it."""
    return 100 * process_seconds / (wall_seconds * cores)


class _MemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def peak_memory_bytes() -> int:
    """The most memory this process has held so far (its peak working set)."""
    return _memory().PeakWorkingSetSize


def memory_now_bytes() -> int:
    """The memory this process holds now (its working set)."""
    return _memory().WorkingSetSize


def _memory() -> _MemoryCounters:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]
    counters = _MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    if not kernel32.K32GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters
