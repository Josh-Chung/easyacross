"""Measures the model of many languages on this PC (issue #2, docs/more-languages-prd.md, "The PC test").

load: both sources at the live pace through a session of the app itself --
its speech models, its streams and their pieces -- each with its own spoken
language, without the window and the translator. It reports each source's
real-time factor, how long after being spoken each word shows
(phase-2-execution.md Step 3: 90% within 1.2 s), any notice a stream gave
but listening, every step that took longer than the sound it was given with
the busiest programs then, the process's CPU share and its peak memory. The
models load first, from the data folder.

accuracy: one language at a time, as fast as the PC can, the sentences
joined with a pause before each. It reports the error rate, how many of each
sentence's first words are right -- the first 4 characters in Japanese,
Korean and Chinese, the first 2 words otherwise: after a pause they are the
model's weak spot -- and how many sentences end with an end mark, which one
sentence per line needs. Each is given for every sentence and again without
those whose reference holds digits: the model writes numbers as words (七十八
for 78), which counts as errors though it heard them right.

The sentences are the start of FLEURS' test split (Google, CC BY 4.0), one
recording of each, in the data folder's test-sets/fleurs/LANGUAGE/ with the
set's own test.tsv; English and Chinese together play the public slice of
the PC test. Only numbers are printed, unless --show asks for the sentences.

A re-read model (recognition/rereading.py) is measured as the app runs it. A
word counts once, from its own time to the first reading that shows a word
there, though a later reading may still change it. --pause shortens the
silence between the sentences: with little of it a re-read model works
harder, as on a film or a talk.

Run from the repository root, with the app closed and the PC plugged in:
    .venv/Scripts/python tools/measure_languages.py load --pc ja --mic en_zh --minutes 10
    .venv/Scripts/python tools/measure_languages.py accuracy ja ko fr
"""

import argparse
import csv
import json
import os
import queue
import struct
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_pipeline import LoopedRecording, RecordingStream, recording_device
from process_load import ProcessLoad
from spoken_times import TokenTap, word_times

from realtime_subtitles.app import speech_models
from realtime_subtitles.audio.convert import RECOGNIZER_RATE
from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.pctest.scoring import Score, first_units_right, score, tokens
from realtime_subtitles.pctest.speed import cpu_percent, peak_memory_bytes, run_stream
from realtime_subtitles.pctest.test_set import SLICE_WAV, read_wav_16k, slice_dir
from realtime_subtitles.pipeline.session import Session, StreamPlan
from realtime_subtitles.pipeline.stream_worker import LISTENING, StreamNotice
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, FINAL, MICROPHONE, PC_AUDIO, RecognitionEvent, pieces_of
from realtime_subtitles.recognition.sherpa_engine import DEFAULT_THREADS, WHOLE_SENTENCE, EngineMaker, SherpaTransducerEngine, load_transducer

FOLDERS = {"ar": "ar_eg", "de": "de_de", "en": "en_us", "es": "es_419", "fr": "fr_fr", "hi": "hi_in", "it": "it_it",
           "ja": "ja_jp", "ko": "ko_kr", "nl": "nl_nl", "pt": "pt_br", "ru": "ru_ru", "tr": "tr_tr", "uk": "uk_ua",
           "vi": "vi_vn", "zh": "cmn_hans_cn"}  # FLEURS' own folder names
BY_CHARACTER = ("ja", "ko", "zh")
PAUSE_SECONDS = 2.5  # longer than the silence that closes a line
LINE_CLOSING_SILENCE = 1.2  # Settings Contract row 19
WINDOW_SECONDS = 0.04  # the window reads its queue this often: the worst case for the screen
PARTIAL_TARGET = 1.2  # Step 3: 90% of words on screen within this
SAME_WORD = 0.1  # s: a re-reading may move a word's time this much
END_MARKS = "。.？?！!।؟…"
WAVE_PCM, WAVE_FLOAT = 1, 3


@dataclass(frozen=True)
class Clip:
    reference: str
    samples: np.ndarray  # 16 kHz mono float32


def read_wav(path: Path) -> np.ndarray:
    """A 16 kHz mono WAV of 16-bit numbers or 32-bit decimals (FLEURS has both); Python's wave reads only the first."""
    data, at, form = path.read_bytes(), 12, None
    while at + 8 <= len(data):
        name, size = data[at : at + 4], struct.unpack_from("<I", data, at + 4)[0]
        if name == b"fmt ":
            form = struct.unpack_from("<HHIIHH", data, at + 8)
        elif name == b"data" and form is not None:
            kind, channels, rate, _, _, bits = form
            body = data[at + 8 : at + 8 + size]
            if (channels, rate) == (1, RECOGNIZER_RATE) and (kind, bits) == (WAVE_FLOAT, 32):
                return np.frombuffer(body, "<f4").astype(np.float32)
            if (channels, rate) == (1, RECOGNIZER_RATE) and (kind, bits) == (WAVE_PCM, 16):
                return np.frombuffer(body, "<i2").astype(np.float32) / 32768
            break
        at += 8 + size + size % 2  # chunks are padded to an even length
    raise ValueError(f"{path.name}: not a 16 kHz mono WAV of 16-bit numbers or 32-bit decimals")


def clips_from(folder: Path, count: int) -> list[Clip]:
    """The first count sentences whose recordings are in the folder, one recording of each."""
    recordings = {path.name: path for path in folder.rglob("*.wav")}
    chosen, seen = [], set()
    with (folder / "test.tsv").open(encoding="utf-8", newline="") as table:
        for sentence, name, reference, *_ in csv.reader(table, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(chosen) < count and sentence not in seen and name in recordings:
                seen.add(sentence)
                chosen.append(Clip(reference, read_wav(recordings[name])))
    return chosen


def join(clips: list[Clip], pause: float = PAUSE_SECONDS) -> tuple[np.ndarray, list[float]]:
    """One recording, a pause before each clip and after the last; and where each clip starts, in seconds."""
    silence = np.zeros(round(pause * RECOGNIZER_RATE), np.float32)
    pieces, starts, at = [silence], [], silence.size
    for clip in clips:
        starts.append(at / RECOGNIZER_RATE)
        pieces += [clip.samples, silence]
        at += clip.samples.size + silence.size
    return np.concatenate(pieces), starts


@dataclass
class Judged:
    score: Score
    first_right: int
    first_total: int
    ended: int  # sentences whose last line closes with an end mark
    sentences: int


def no_digits(reference: str) -> bool:
    return not any(character.isdigit() for character in reference)


def judge(events: list[RecognitionEvent], clips: list[Clip], starts: list[float], first: int,
          show=None, keep=None) -> Judged:
    """Each clip scored on the lines that start in its own stretch; a token may be timed a little early.
    keep(reference) says which clips count; None counts all."""
    total = Judged(Score(0, 0), 0, 0, 0, 0)
    for number, clip in enumerate(clips):
        if keep is not None and not keep(clip.reference):
            continue
        total.sentences += 1
        begin = starts[number] - 0.3
        end = starts[number + 1] - 0.3 if number + 1 < len(clips) else float("inf")
        heard = " ".join(event.text for event in events if event.kind == FINAL and begin <= event.start < end)
        total.score += score(clip.reference, heard)
        total.first_right += first_units_right(clip.reference, heard, first)
        total.first_total += min(first, len(tokens(clip.reference)))
        total.ended += heard.rstrip()[-1:] in END_MARKS and bool(heard.strip())
        if show:
            show(f"    said:  {clip.reference}\n    heard: {heard}")
    return total


class WordDelays:
    """Stands in front of one source's engine: how long after being spoken each new word shows."""

    def __init__(self, engine, tap: TokenTap, clock=time.perf_counter):
        self._engine, self._tap, self._clock = engine, tap, clock
        self.pieces = pieces_of(engine)
        self.heard = self.busy = 0.0  # seconds of sound given to the engine, and how long it worked on them
        self.slow: list[tuple[float, float]] = []  # steps longer than the sound they were given: when, how long
        self._began: float | None = None  # when the stream's first sample was captured
        self._counted = 0  # the open line's words already timed
        self.delays: list[float] = []

    def accept(self, samples: np.ndarray) -> list[RecognitionEvent]:
        if self._began is None:
            self._began = self._clock() - samples.size / RECOGNIZER_RATE
        started, phrase_start = self._clock(), getattr(self._engine, "_at", 0.0)
        events = self._engine.accept(samples)
        took = self._clock() - started
        self.busy += took
        self.heard += samples.size / RECOGNIZER_RATE
        if took > self.pieces.seconds:
            self.slow.append((started, took))
        self._time(events, phrase_start)
        return events

    def _time(self, events: list[RecognitionEvent], phrase_start: float) -> None:
        result = self._tap.take()
        if events and result is not None and len(result.timestamps):
            line_start = events[-1].end - result.timestamps[-1]  # the model times words from the line's start
            shown = self._clock() - self._began + WINDOW_SECONDS
            self.delays += [shown - (line_start + at) for at in result.timestamps[self._counted :]]
            self._counted = len(result.timestamps)
        if any(event.kind == FINAL for event in events):
            self._counted = 0

    def finish(self) -> list[RecognitionEvent]:
        return self._engine.finish()


class ReadingTap:
    """Stands in front of a loaded whole-sentence model, keeping each thread's latest reading."""

    def __init__(self, recognizer):
        self._recognizer, self._latest = recognizer, {}

    def __getattr__(self, name):
        return getattr(self._recognizer, name)

    def decode_stream(self, stream) -> None:
        self._recognizer.decode_stream(stream)
        self._latest[threading.get_ident()] = stream.result

    def take(self):
        return self._latest.pop(threading.get_ident(), None)


class RereadDelays(WordDelays):
    """WordDelays for a re-read model: its readings are timed from the phrase's start, and may change their words."""

    rewords = True

    def __init__(self, engine, tap: ReadingTap, clock=time.perf_counter):
        super().__init__(engine, tap, clock)
        self._latest_word = -1.0  # when the newest word already timed was spoken

    def choose(self, one_sentence: bool) -> None:
        self._engine.choose(one_sentence)

    def _time(self, events: list[RecognitionEvent], phrase_start: float) -> None:
        reading = self._tap.take()
        if reading is None or not any(event.text for event in events):
            return
        shown = self._clock() - self._began + WINDOW_SECONDS
        phrase_start -= self._engine.silence_around  # a reading's times begin with its silence
        for at in word_times(reading.tokens, reading.timestamps):
            if phrase_start + at > self._latest_word + SAME_WORD:
                self._latest_word = phrase_start + at
                self.delays.append(shown - self._latest_word)


def share_within(delays: list[float], target: float) -> float:
    return sum(delay <= target for delay in delays) / len(delays)


def _folder(spec: models.ModelSpec, root: Path | None) -> Path:
    return root / spec.key if root else models.model_dir(spec)


def _audio_for(spoken: str, seconds: float, offset: float, pause: float = PAUSE_SECONDS) -> np.ndarray:
    """The recordings for a spoken language, repeated to last seconds, begun offset of the way through."""
    if spoken == EN_ZH:
        once = read_wav_16k(slice_dir() / SLICE_WAV)
    else:
        languages = ("ja", "ko", "fr", "en") if spoken == DETECT else (spoken,)
        once, _ = join([clip for code in languages for clip in
                        clips_from(data_root() / "test-sets" / "fleurs" / FOLDERS[code], 60 // len(languages))], pause)
    once = np.roll(once, -round(once.size * offset))
    length = round(seconds * RECOGNIZER_RATE)
    return np.tile(once, int(np.ceil(length / once.size)))[:length]


def _reread(key: str) -> bool:
    return models.load_model_spec(key).kind in WHOLE_SENTENCE


def _tap_for(key: str):
    return ReadingTap if _reread(key) else TokenTap


def load_command(args) -> dict:
    """Both sources at the live pace for args.minutes."""
    chosen = {source: spoken for source, spoken in ((PC_AUDIO, args.pc), (MICROPHONE, args.mic)) if spoken != "off"}
    recordings = {source: LoopedRecording(_audio_for(spoken, args.minutes * 60, 0.5 * number, args.pause))
                  for number, (source, spoken) in enumerate(chosen.items())}
    taps, engines = {}, {}

    def tapped(key: str, *settings) -> EngineMaker:
        maker = EngineMaker(key, *settings)
        taps[key] = maker.recognizer = _tap_for(key)(maker.recognizer)  # the model's word times
        return maker

    speech_models.EngineMaker = tapped
    speech = speech_models.SpeechModels()
    speech.use(args.threads, LINE_CLOSING_SILENCE)
    began = time.perf_counter()
    for source, spoken in chosen.items():
        engine, key = speech.engine(source, spoken).result(), models.for_spoken(spoken)[0].key
        engines[source] = (RereadDelays if _reread(key) else WordDelays)(engine, taps[key])
    print(f"loaded in {time.perf_counter() - began:.0f} s", file=sys.stderr, flush=True)
    plans = [StreamPlan(source, lambda source=source: RecordingStream(recording_device(source), recordings[source]),
                        lambda source=source: engines[source]) for source in chosen]
    ui: queue.Queue = queue.Queue()
    session = Session(plans, ui, dict, echo_guard=None)
    load, started, cpu = ProcessLoad(), time.perf_counter(), time.process_time()
    load.start(time.perf_counter, started)
    session.start()
    time.sleep(args.minutes * 60)
    wall, cpu = time.perf_counter() - started, time.process_time() - cpu
    session.stop()
    load.stop()
    notices = [item for item in (ui.get() for _ in range(ui.qsize())) if isinstance(item, StreamNotice)]
    report = {"minutes": args.minutes, "threads": args.threads, "cpu_percent": round(cpu_percent(cpu, wall, os.cpu_count()), 1),
              "peak_memory_mb": round(peak_memory_bytes() / 2**20), "streams": {}}
    for source, spoken in chosen.items():
        delays = engines[source].delays
        report["streams"][source] = {
            "spoken": spoken, "real_time_factor": round(engines[source].busy / engines[source].heard, 3),
            "notices": [item.kind for item in notices if item.source == source and item.kind != LISTENING],
            "slow_steps": [{"at": round(at - started, 1), "seconds": round(took, 2),
                            "busiest": load.busiest_during(at - started, at - started + took)}
                           for at, took in engines[source].slow],
            "words": len(delays), "within_target": round(share_within(delays, PARTIAL_TARGET), 3) if delays else None,
            "delay_p90": round(float(np.percentile(delays, 90)), 2) if delays else None}
    return report


def accuracy_command(args) -> dict:
    """Each language alone, as fast as the PC can."""
    many, _ = models.for_spoken(DETECT)
    clips = {code: clips_from(data_root() / "test-sets" / "fleurs" / FOLDERS[code], args.clips) for code in args.languages}
    recognizer, makers = None, {}
    report = {"told": "the language" if not args.detect else DETECT, "languages": {}}
    for code in args.languages:
        audio, starts = join(clips[code])
        spec = many if args.detect or args.streaming else models.for_spoken(code)[0]
        if _reread(spec.key):
            if spec.key not in makers:
                makers[spec.key] = EngineMaker(spec.key, args.threads)
            engine = makers[spec.key](PC_AUDIO, code)
        else:
            recognizer = recognizer or load_transducer(spec, _folder(spec, args.models), args.threads, LINE_CLOSING_SILENCE)
            engine = SherpaTransducerEngine(spec, Path(), PC_AUDIO, recognizer=recognizer,
                                            language=DETECT if args.detect else code)
        events, speed = run_stream(engine, audio, pieces_of(engine).seconds, paced=False, lead_seconds=pieces_of(engine).lead)
        first, found = 4 if code in BY_CHARACTER else 2, {"model": spec.key, "real_time_factor": round(speed.real_time_factor, 3)}
        for name, keep, show in (("all", None, print if args.show else None), ("without_digits", no_digits, None)):
            result = judge(events, clips[code], starts, first, show, keep)
            found[name] = {
                "errors": result.score.errors, "units": result.score.reference_tokens, "rate": round(result.score.rate, 4),
                "first_right": result.first_right, "first_total": result.first_total,
                "ended": result.ended, "sentences": result.sentences}
        report["languages"][code] = found
        print(code, json.dumps(report["languages"][code]), flush=True)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Measure the model of many languages on this PC (issue #2).")
    parser.add_argument("--threads", type=int, default=DEFAULT_THREADS)
    parser.add_argument("--models", type=Path, help="for accuracy: read the models from this folder instead of the data folder's")
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser("load", help="both sources at the live pace")
    load.add_argument("--pc", default="ja", help="a language code, en_zh, detect or off")
    load.add_argument("--mic", default="en_zh", help="a language code, en_zh, detect or off")
    load.add_argument("--minutes", type=float, default=10)
    load.add_argument("--pause", type=float, default=PAUSE_SECONDS, help="seconds of silence between sentences")
    accuracy = commands.add_parser("accuracy", help="error rates and first words, language by language")
    accuracy.add_argument("languages", nargs="+", choices=sorted(FOLDERS))
    accuracy.add_argument("--clips", type=int, default=40, help="sentences a language")
    accuracy.add_argument("--detect", action="store_true", help="let the model find the language")
    accuracy.add_argument("--streaming", action="store_true", help="the model of many languages, though another is re-read")
    accuracy.add_argument("--show", action="store_true", help="print each sentence and what was heard")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    report = load_command(args) if args.command == "load" else accuracy_command(args)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
