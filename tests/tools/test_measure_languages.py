"""The measuring tool for the model of many languages (issue #2, docs/more-languages-prd.md, the PC test)."""

import struct
from types import SimpleNamespace

import numpy as np
import pytest

from measure_languages import (AT_A_PAUSE, WHILE_SPOKEN, WINDOW_SECONDS, FileRecording, ReadingTap, RereadDelays, WindowTimer, WordDelays, clips_from, join, judge, no_digits, read_wav, share_within)
from measure_pipeline import LoopedRecording
from realtime_subtitles.pipeline.coordinator import NOT_TRANSLATED, PENDING, TRANSLATED, Line
from realtime_subtitles.recognition.engine import FINAL, MICROPHONE, PARTIAL, PC_AUDIO, Pieces, RecognitionEvent

RATE = 16000


def wav_bytes(kind: int, data: bytes, width: int, rate: int = RATE) -> bytes:
    form = struct.pack("<HHIIHH", kind, 1, rate, rate * width, width, width * 8)
    chunks = b"fmt " + struct.pack("<I", len(form)) + form + b"LIST" + struct.pack("<I", 3) + b"abc\0" \
        + b"data" + struct.pack("<I", len(data)) + data
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks


def test_a_recording_is_read_whether_it_holds_whole_numbers_or_decimals(tmp_path):
    (tmp_path / "whole.wav").write_bytes(wav_bytes(1, struct.pack("<3h", 0, 16384, -32768), 2))
    (tmp_path / "decimal.wav").write_bytes(wav_bytes(3, struct.pack("<3f", 0.0, 0.5, -1.0), 4))
    for name in ("whole.wav", "decimal.wav"):
        samples = read_wav(tmp_path / name)
        assert samples.dtype == np.float32 and samples.tolist() == [0.0, 0.5, -1.0]


def test_a_recording_at_another_rate_is_refused(tmp_path):
    (tmp_path / "cd.wav").write_bytes(wav_bytes(1, b"\0\0", 2, rate=44100))
    with pytest.raises(ValueError, match="cd.wav"):
        read_wav(tmp_path / "cd.wav")


def test_each_sentence_is_taken_once_and_only_if_its_recording_is_there(tmp_path):
    (tmp_path / "wavs").mkdir()
    for name in ("a.wav", "b.wav", "d.wav"):
        (tmp_path / "wavs" / name).write_bytes(wav_bytes(1, b"\0\0", 2))
    (tmp_path / "test.tsv").write_text("7\ta.wav\tUn.\tun\n7\tb.wav\tUn.\tun\n8\tc.wav\tDeux.\tdeux\n9\td.wav\tTrois \"3\".\ttrois\n",
                                       encoding="utf-8")
    assert [clip.reference for clip in clips_from(tmp_path, 10)] == ["Un.", "Trois \"3\"."]
    assert len(clips_from(tmp_path, 1)) == 1


def clip(reference: str, seconds: float):
    return SimpleNamespace(reference=reference, samples=np.ones(round(seconds * RATE), np.float32))


def test_the_sentences_are_joined_with_a_pause_before_each():
    audio, starts = join([clip("a", 1.0), clip("b", 2.0)], pause=2.5)
    assert starts == [2.5, 6.0] and audio.size == round(10.5 * RATE)
    assert audio[: 40000].max() == 0 and audio[40000] == 1


def final(text, start):
    return RecognitionEvent(FINAL, text, PC_AUDIO, start, start + 1, "")


def test_each_sentence_is_judged_by_the_lines_that_start_in_its_own_stretch():
    clips = [clip("東京へ行きます。", 1.0), clip("はい、そうです。", 2.0)]
    events = [final("東京へ", 2.6), RecognitionEvent(PARTIAL, "無視", PC_AUDIO, 2.6, 3, ""), final("行きます。", 3.2),
              final("そうです", 6.4)]
    result = judge(events, clips, [2.5, 6.0], first=4)
    assert (result.score.errors, result.score.reference_tokens) == (2, 13)
    assert (result.first_right, result.first_total) == (6, 8)  # the second lost はい
    assert (result.ended, result.sentences) == (1, 2)  # only the first closes with an end mark


def test_sentences_with_digits_can_be_judged_apart_for_the_model_writes_numbers_as_words():
    clips = [clip("78ある。", 1.0), clip("羽を持ち、飛ぶ。", 2.0)]
    events = [final("七十八ある。", 2.6), final("羽を持ち、飛ぶ。", 6.1)]
    every, without = (judge(events, clips, [2.5, 6.0], 4, keep=keep) for keep in (None, no_digits))
    assert (every.score.errors, every.sentences) == (3, 2)
    assert (without.score.errors, without.first_right, without.first_total, without.sentences) == (0, 4, 4, 1)


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def test_a_word_s_delay_runs_from_when_it_was_spoken_to_when_the_window_shows_it():
    clock = Clock()
    results = iter([([0.2], [0.2]), ([0.2, 0.7], [0.2, 0.7])])  # the model's running times, line by line

    class Engine:
        def accept(self, samples):
            self.times = next(results)[0]
            clock.now += 0.1  # the model works 0.1 s on each chunk
            return [RecognitionEvent(PARTIAL, "x", PC_AUDIO, 1.0, 1.0 + self.times[-1], "")]

    engine = Engine()
    tap = SimpleNamespace(take=lambda: SimpleNamespace(timestamps=engine.times))
    delays = WordDelays(engine, tap, clock)
    chunk = np.zeros(RATE * 2, np.float32)  # captured from 98 to 100 on the clock
    delays.accept(chunk)
    assert delays.delays == pytest.approx([100.1 - (98 + 1.2) + WINDOW_SECONDS])
    clock.now = 102.0
    delays.accept(chunk)
    assert delays.delays[1:] == pytest.approx([102.1 - (98 + 1.7) + WINDOW_SECONDS])  # the new word only


def test_a_step_longer_than_its_piece_is_kept_with_when_it_began():
    """One such step is how a stream begins to fall behind: what the PC was doing then is looked up."""
    clock, took = Clock(), iter([0.1, 0.9, 0.2])

    class Engine:
        pieces = Pieces(0.56, 0.11)

        def accept(self, samples):
            clock.now += next(took)
            return []

    delays = WordDelays(Engine(), SimpleNamespace(take=lambda: None), clock)
    for _ in range(3):
        delays.accept(np.zeros(8960, np.float32))
    assert delays.slow == [(pytest.approx(100.1), pytest.approx(0.9))]
    assert (delays.heard, delays.busy) == (pytest.approx(1.68), pytest.approx(1.2))


def test_the_share_within_a_target_is_of_all_the_delays():
    assert share_within([0.5, 1.0, 1.2, 1.3], 1.2) == 0.75


def test_a_re_read_word_is_timed_once_from_its_place_in_the_phrase_to_the_first_reading_that_shows_it():
    now, readings = [100.0], [(["\u2581un"], [0.8]), (["\u2581an", "\u2581deux"], [0.85, 1.3])]
    model = SimpleNamespace(decode_stream=lambda stream: setattr(
        stream, "result", SimpleNamespace(tokens=readings[0][0], timestamps=readings.pop(0)[1])))
    tap = ReadingTap(model)

    class Engine:
        pieces, _at, silence_around = Pieces(1.0), 2.0, 0.3  # the phrase began 2 s into the stream

        def accept(self, samples):
            now[0] += 0.2  # what the reading takes
            tap.decode_stream(SimpleNamespace())
            return [RecognitionEvent(PARTIAL, "words", PC_AUDIO, 2.0, 4.0, "")]

    timed = RereadDelays(Engine(), tap, clock=lambda: now[0])
    timed.accept(np.zeros(3 * RATE, np.float32))  # captured from 97.0 on: "un", spoken at 2.5, shows at 3.2
    now[0] += 0.8
    timed.accept(np.zeros(RATE, np.float32))  # "un" reworded is not new; "deux", spoken at 3.0, shows at 4.2
    assert timed.delays == pytest.approx([0.7 + WINDOW_SECONDS, 1.2 + WINDOW_SECONDS])


@pytest.mark.parametrize("phrase, closed_by", [(None, AT_A_PAUSE), (np.zeros(1), WHILE_SPOKEN)])
def test_a_re_read_line_is_timed_from_its_last_word_and_says_what_closed_it(phrase, closed_by):
    result = SimpleNamespace(tokens=["\u2581un", "\u2581deux", "\u2581trois"], timestamps=[0.5, 1.0, 2.0])
    tap = ReadingTap(SimpleNamespace(decode_stream=lambda stream: setattr(stream, "result", result)))

    class Engine:
        pieces, _at, silence_around, _phrase = Pieces(1.0), 2.0, 0.0, phrase

        def accept(self, samples):
            tap.decode_stream(SimpleNamespace())
            return [RecognitionEvent(FINAL, "Un deux.", PC_AUDIO, 2.5, 3.5, "")]  # "trois" is the next line's

    timed = RereadDelays(Engine(), tap, clock=lambda: 100.0)
    timed.accept(np.zeros(5 * RATE, np.float32))  # captured from 95.0 on
    assert timed.lines == [(3.5, pytest.approx(98.0), closed_by)]  # "deux", 3.0 s into the stream


def test_a_re_read_line_that_closes_with_no_new_reading_is_timed_from_the_last_one():
    now, result = [100.0], SimpleNamespace(tokens=["\u2581un", "\u2581deux"], timestamps=[0.5, 1.0])
    tap = ReadingTap(SimpleNamespace(decode_stream=lambda stream: setattr(stream, "result", result)))

    class Engine:
        pieces, _at, silence_around, _phrase = Pieces(1.0), 2.0, 0.0, np.zeros(1)

        def accept(self, samples):
            if samples.size == 5 * RATE:
                tap.decode_stream(SimpleNamespace())
                return [RecognitionEvent(PARTIAL, "un deux", PC_AUDIO, 2.5, 5.0, "")]
            self._phrase = None
            return [RecognitionEvent(FINAL, "un deux", PC_AUDIO, 2.5, 6.0, "")]

    timed = RereadDelays(Engine(), tap, clock=lambda: now[0])
    timed.accept(np.zeros(5 * RATE, np.float32))  # captured from 95.0 on
    now[0] += 1.0
    timed.accept(np.zeros(RATE, np.float32))
    assert timed.lines == [(6.0, pytest.approx(98.0), AT_A_PAUSE)] and len(timed.delays) == 2


def test_the_window_s_lines_and_translations_are_timed_as_they_reach_it():
    now, handled = [100.0], []
    engine = RereadDelays(SimpleNamespace(pieces=Pieces(1.0)), None)
    engine.lines = [(4.0, 98.5, WHILE_SPOKEN)]
    timer = WindowTimer(SimpleNamespace(handle=handled.append), {MICROPHONE: engine}, clock=lambda: now[0])

    def line(number, end, status):
        return Line(number, RecognitionEvent(FINAL, "words", MICROPHONE, 0.0, end, ""), "", status)

    items = [line(1, 3.5, PENDING), line(2, 9.0, PENDING)]  # the microphone's clock runs half a piece behind the engine's
    for item in items:
        timer.handle(item)
    now[0] += 0.7
    items += [line(1, 3.5, TRANSLATED), line(2, 9.0, NOT_TRANSLATED)]
    for item in items[2:]:
        timer.handle(item)
    assert handled == items  # the window got every one
    assert timer.finals == [(MICROPHONE, WHILE_SPOKEN, 1.5)] and timer.translations == [pytest.approx(0.7)]
    report = timer.report()
    assert (report["lines_not_timed"], report["not_translated"]) == (1, 1)
    assert report["finals"][MICROPHONE]["within_own_limit"] == 1.0 and report["translations_within"] == 1.0


def test_a_recording_played_from_a_file_gives_the_same_frames_and_keeps_no_sound_in_memory():
    sound = np.arange(1000, dtype=np.float32)
    from_file, in_memory = FileRecording(sound), LoopedRecording(sound)
    for first, count in ((0, 480), (100, 7), (2990, 20), (3000 * 5 + 1, 480)):  # the third runs over the end, and loops
        assert np.array_equal(from_file.frames(first, count), in_memory.frames(first, count))
    assert not any(isinstance(kept, np.ndarray) for kept in vars(from_file).values())
