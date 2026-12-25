"""Re-reading (issue #2, docs/more-languages-prd.md F5), with a fake model whose words sit at known times."""

from types import SimpleNamespace

import numpy as np
import pytest

from realtime_subtitles.recognition import rereading
from realtime_subtitles.recognition.engine import FINAL, PARTIAL, PC_AUDIO
from realtime_subtitles.recognition.rereading import LEAD, LONG, PIECE_SECONDS, READ_EVERY, SLOWER, RereadingEngine

RATE = 16000
PIECE = round(PIECE_SECONDS * RATE)
HEARD = 0.3  # a word is read once this much of its sound is there


def voiced(seconds: float, spans, quiet: bool = False) -> np.ndarray:
    """Sound of whole pieces: voice in the spans, silence elsewhere.

    Each voiced sample tells the fake model where it is on the stream's clock: 0.125 + its index * 2**-24, the
    boost doubling it exactly, since every voiced piece starts at 0.25. Quiet voice is too faint to be loud."""
    x = np.zeros(round(seconds / PIECE_SECONDS) * PIECE, np.float32)
    for a, b in spans:
        first, last = round(a / PIECE_SECONDS) * PIECE, round(b / PIECE_SECONDS) * PIECE
        index = np.arange(first, last)
        x[first:last] = 0.001 if quiet else 0.125 + index * 2.0**-24
        if not quiet:
            x[first:last:PIECE] = 0.25
    return x


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class Model:
    """A whole-sentence model: the words whose sound a reading holds, each timed from the reading's start."""

    def __init__(self, words, clock: Clock, cost=lambda seconds: 0.0, period_at_edge: bool = False):
        self.words, self.clock, self.cost, self.period_at_edge = words, clock, cost, period_at_edge
        self.reads: list[tuple[float, float]] = []  # each reading's start on the stream's clock, and its length

    def create_stream(self):
        stream = SimpleNamespace(sound=None, result=None)
        stream.accept_waveform = lambda rate, sound: setattr(stream, "sound", np.asarray(sound))
        return stream

    def decode_stream(self, stream) -> None:
        sound = stream.sound
        self.clock.now += self.cost(sound.size / RATE)
        place = np.flatnonzero((sound >= 0.25) & (sound < 0.5))
        tokens, times = [], []
        if place.size:
            k = place[0]
            start = (round((float(sound[k]) / 2 - 0.125) * 2**24) - k) / RATE
            end = start + sound.size / RATE
            self.reads.append((round(start, 3), sound.size / RATE))
            for at, token in self.words:
                if start <= at and at + HEARD <= end:
                    tokens.append(token)
                    times.append(at - start)
            if tokens and self.period_at_edge and tokens[-1][-1] not in ".?!":
                tokens[-1] += "."
        else:
            self.reads.append((None, sound.size / RATE))
        stream.result = SimpleNamespace(tokens=tokens, timestamps=times)


class Detector:
    """Hears voice wherever the sound is not silence, or never."""

    def __init__(self, deaf: bool = False):
        self.deaf = deaf

    def hears(self, samples: np.ndarray) -> bool:
        return not self.deaf and bool(np.abs(samples).max() > 0)


def make(words, cost=lambda seconds: 0.0, deaf: bool = False, period_at_edge: bool = False, read_every: float = READ_EVERY):
    clock = Clock()
    model = Model(words, clock, cost, period_at_edge)
    return RereadingEngine(model, Detector(deaf), PC_AUDIO, "fr", read_every, clock), model


def run(engine, sound: np.ndarray, finish: bool = True) -> list:
    """The events, each with the stream time at which it came out."""
    out = []
    for i in range(0, sound.size, PIECE):
        out += [((i + PIECE) / RATE, event) for event in engine.accept(sound[i : i + PIECE])]
    if finish:
        out += [(sound.size / RATE, event) for event in engine.finish()]
    return out


def words(text: str, start: float, step: float = 0.3):
    return [(start + i * step, "\u2581" + word) for i, word in enumerate(text.split())]


def finals(events):
    return [event for _, event in events if event.kind == FINAL]


def partials(events):
    return [event for _, event in events if event.kind == PARTIAL]


def test_words_show_while_spoken_and_the_line_closes_at_the_pause():
    engine, _ = make(words("bonjour je suis ici", 0.5))
    events = run(engine, voiced(4.0, [(0.448, 2.24)]))

    shown = [event.text for event in partials(events)]
    assert shown[0] and shown[-1] == "bonjour je suis ici" and len(shown) >= 2
    (line,) = finals(events)
    assert line.text == "bonjour je suis ici" and line.source == PC_AUDIO and line.spoken == "fr" and line.language == ""
    assert line.start == pytest.approx(0.5, abs=0.01)
    when = next(at for at, event in events if event.kind == FINAL)
    assert 2.24 + rereading.PAUSE <= when < 2.24 + rereading.PAUSE + PIECE_SECONDS  # quiet for PAUSE ends it


def test_the_phrase_is_read_again_every_step_and_less_often_when_a_reading_is_slow():
    engine, model = make([])
    run(engine, voiced(6.0, [(0.0, 6.0)]), finish=False)
    steps = np.diff([length for _, length in model.reads])
    assert all(READ_EVERY <= step < READ_EVERY + PIECE_SECONDS for step in steps)
    assert max(steps) == pytest.approx(3 * PIECE_SECONDS)  # not a fourth piece: that showed words 0.2 s later

    engine, model = make([], cost=lambda seconds: 1.0)
    run(engine, voiced(8.0, [(0.0, 8.0)]), finish=False)
    steps = np.diff([length for _, length in model.reads])
    assert all(SLOWER * 1.0 <= step < SLOWER + PIECE_SECONDS for step in steps)


def test_a_sentence_closes_while_people_go_on_once_two_readings_agree():
    said = words("une phrase ici.", 0.2) + words("et une autre encore", 1.4)
    engine, _ = make(said)
    events = run(engine, voiced(6.0, [(0.0, 4.032)]))

    first, second = finals(events)
    assert first.text == "une phrase ici." and second.text == "et une autre encore"
    when = next(at for at, event in events if event.kind == FINAL)
    assert when < 4.032  # before the pause
    assert when >= 1.4 + rereading.TAIL  # the words after its end are TAIL old
    assert first.end == pytest.approx(1.4 - rereading.BACK, abs=0.01) and second.start == pytest.approx(1.4, abs=0.01)


def test_with_one_sentence_per_line_off_only_the_pause_closes_a_line():
    said = words("une phrase ici.", 0.2) + words("et une autre encore", 1.4)
    engine, _ = make(said)
    engine.choose(False)
    (line,) = finals(run(engine, voiced(6.0, [(0.0, 4.032)])))
    assert line.text == "une phrase ici. et une autre encore"


def test_an_end_at_the_edge_of_the_sound_shows_once_two_readings_agree():
    engine, _ = make(words("bonjour je suis ici", 0.5), period_at_edge=True)
    events = run(engine, voiced(6.0, [(0.448, 4.032)]), finish=False)
    shown = [event.text for event in partials(events)]
    assert shown[-1] == "bonjour je suis ici" and not any(text.endswith(".") for text in shown)
    assert [line.text for line in finals(events)] == ["bonjour je suis ici."]  # two readings agree on its end


def test_a_long_phrase_with_no_sentence_end_is_cut_at_its_longest_gap():
    said = words(" ".join(f"m{i}" for i in range(16)), 0.2) + words(" ".join(f"n{i}" for i in range(20)), 6.0)
    engine, _ = make(said)
    events = run(engine, voiced(14.0, [(0.0, 12.096)]), finish=False)
    first = finals(events)[0]
    assert first.text == " ".join(f"m{i}" for i in range(16))  # the gap from 4.7 s to 6.0 s
    assert next(at for at, event in events if event.kind == FINAL) <= LONG + READ_EVERY + PIECE_SECONDS


def test_long_sound_with_no_words_is_let_go_but_its_lead():
    engine, model = make([])
    assert run(engine, voiced(30.0, [(0.0, 30.0)])) == []
    assert max(length for _, length in model.reads) < LONG + READ_EVERY + PIECE_SECONDS


def test_a_phrase_with_no_gap_to_cut_at_closes_whole_once_very_long():
    engine, _ = make([(0.3, "\u2581seul")])
    events = run(engine, voiced(22.0, [(0.0, 22.0)]), finish=False)
    assert [line.text for line in finals(events)] == ["seul"]


def test_loud_sound_keeps_reading_when_the_detector_hears_no_voice():
    engine, _ = make(words("la la la chanson", 0.5), deaf=True)
    (line,) = finals(run(engine, voiced(5.0, [(0.0, 3.136)])))
    assert line.text == "la la la chanson"


def test_quiet_voice_opens_a_phrase_only_when_the_detector_hears_it():
    engine, model = make([])
    run(engine, voiced(4.0, [(0.0, 3.136)], quiet=True))
    assert model.reads

    engine, model = make([], deaf=True)
    run(engine, voiced(4.0, [(0.0, 3.136)], quiet=True))
    assert model.reads == []


def test_a_phrase_keeps_the_sound_from_just_before_the_voice():
    engine, model = make(words("bonjour", 2.3))
    run(engine, voiced(5.0, [(2.24, 3.36)]))
    start, _ = model.reads[0]
    assert start == pytest.approx(2.24 + PIECE_SECONDS - LEAD, abs=0.001)


def test_finish_closes_the_open_phrase():
    engine, _ = make(words("bonjour je suis", 0.5))
    events = run(engine, voiced(2.24, [(0.0, 2.24)]))
    assert [line.text for line in finals(events)] == ["bonjour je suis"]
    assert engine.finish() == []


def test_shown_words_that_a_last_reading_takes_back_close_as_an_empty_line():
    engine, model = make(words("euh", 0.5))
    events = run(engine, voiced(1.792, [(0.0, 1.792)]), finish=False)
    assert [event.text for event in partials(events)] == ["euh"]
    model.words = []
    (line,) = finals(run(engine, voiced(1.344, [])))
    assert line.text == ""

    engine, model = make([])
    assert run(engine, voiced(4.0, [(0.0, 2.0)])) == []  # nothing shown: nothing to let go


def test_the_silence_a_model_needs_is_around_each_reading_and_out_of_its_times():
    plain, _ = make(words("bonjour je suis", 0.5))
    around, model = make(words("bonjour je suis", 0.5))
    around.silence_around, sounds, decode = 0.3, [], model.decode_stream
    model.decode_stream = lambda stream: (sounds.append(stream.sound), decode(stream))
    sound = voiced(4.0, [(0.0, 2.24)])
    (expected,), (line,) = finals(run(plain, sound)), finals(run(around, sound))
    edge = round(0.3 * RATE)
    assert sounds and not any(heard[:edge].any() or heard[-edge:].any() for heard in sounds)
    assert (line.text, line.end) == (expected.text, expected.end) and line.start == pytest.approx(expected.start, abs=0.01)


def test_a_long_phrase_is_cut_at_a_recent_gap_not_a_longer_old_one():
    said = words(" ".join(f"m{i}" for i in range(14)), 0.2) + words(" ".join(f"n{i}" for i in range(10)), 5.0)
    said += words(" ".join(f"o{i}" for i in range(20)), 8.3)  # gaps of 0.9 s at 5 s, and of 0.6 s at 8.3 s
    engine, _ = make(said)
    events = run(engine, voiced(15.0, [(0.0, 14.0)]), finish=False)
    when, first = next((at, event) for at, event in events if event.kind == FINAL)
    assert first.text.endswith("n9") and when - 7.7 <= 2.5  # its last word was at 7.7 s


def test_a_slow_reading_leaves_only_newer_gaps_to_cut_at():
    said = words(" ".join(f"m{i}" for i in range(60)), 0.2)
    said = [(at + (0.2 if at > 7.4 else 0.0), word) for at, word in said]  # a gap that is too old after a slow reading
    engine, model = make(said, cost=lambda seconds: seconds / 9)
    size, late = PIECE, []
    sound = voiced(20.0, [(0.0, 19.0)])
    for i in range(0, sound.size, size):
        model.clock.now = max(model.clock.now, (i + size) / RATE)
        for event in engine.accept(sound[i : i + size]):
            if event.kind == FINAL:
                last = max(at for at, _ in said if at <= event.end)
                late.append(model.clock.now - last)
    assert late and max(late) <= 2.5


def test_a_cut_never_splits_a_word():
    said = []
    for i in range(30):  # each word in two tokens, its longest gap inside it
        said += [(0.2 + i * 0.5, f"\u2581a{i}"), (0.2 + i * 0.5 + 0.35, "b")]
    engine, _ = make(said)
    lines = finals(run(engine, voiced(16.0, [(0.0, 15.4)])))
    assert len(lines) > 1 and all(line.text.endswith("b") and line.text.startswith("a") for line in lines)


def test_a_line_closes_when_sound_goes_on_with_no_new_words():
    engine, _ = make(words("bonjour je suis ici", 0.5) + words("encore moi", 6.0))
    events = run(engine, voiced(9.0, [(0.0, 8.064)]))
    when, first = next((at, event) for at, event in events if event.kind == FINAL)
    assert first.text == "bonjour je suis ici" and 1.4 + rereading.STILL <= when <= 1.4 + 2.5
    assert [line.text for line in finals(events)] == ["bonjour je suis ici", "encore moi"]


def test_the_pause_needs_no_reading_when_the_last_one_heard_every_word():
    engine, model = make(words("bonjour je suis ici", 0.5))
    events = run(engine, voiced(4.0, [(0.0, 1.792)]))
    lengths = [length for _, length in model.reads]
    (line,) = finals(events)
    assert line.text == "bonjour je suis ici" and lengths == pytest.approx([3 * PIECE_SECONDS * n for n in range(1, len(lengths) + 1)])


def test_a_model_may_be_cut_earlier_than_long():
    clock = Clock()
    engine = RereadingEngine(Model(words(" ".join(f"m{i}" for i in range(40)), 0.2), clock), Detector(), PC_AUDIO, "fr",
                             clock=clock, long=5.0)
    events = run(engine, voiced(10.0, [(0.0, 9.0)]), finish=False)
    assert next(at for at, event in events if event.kind == FINAL) < 6.0


def test_one_syllable_with_no_voice_is_not_a_line():
    """Music and noise read as "geu." or "eung." again and again in a film (docs/pc-test-report.md)."""
    sound = voiced(4, [(0.5, 2.5)])
    engine, _ = make([(1.0, "\uadf8")], deaf=True)
    assert run(engine, sound) == []
    engine, _ = make([(1.0, "\uadf8")])
    assert [event.text for event in finals(run(engine, sound))] == ["\uadf8"]  # a voice was heard: it may be an answer


def test_longer_words_are_a_line_though_the_detector_hears_no_voice():
    """A song, or people over loud music."""
    engine, _ = make([(1.0, "\ub204"), (1.2, "\uad6c")], deaf=True)
    assert [event.text for event in finals(run(engine, voiced(4, [(0.5, 2.5)])))] == ["\ub204\uad6c"]
