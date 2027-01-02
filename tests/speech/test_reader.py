"""Reading aloud (docs/read-aloud.md F1, F2): one reading at a time, whole, stopped at once, and always ended."""

import threading
import time
from itertools import groupby

import pytest

from realtime_subtitles.infra import log
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.speech.reader import PIECE, Reader, pieces
from realtime_subtitles.speech.voices import Sound, Voice

ENGLISH, CHINESE = Voice("zira", "Zira", "en-US"), Voice("huihui", "Huihui", "zh-CN")


class FakeVoices:
    def __init__(self, seconds=0.0, fail_on=""):
        self.voices, self.spoken, self._seconds, self._fail_on = [ENGLISH, CHINESE], [], seconds, fail_on

    def installed(self):
        return list(self.voices), "zira"

    def speak(self, text, voice, slowly):
        if self._fail_on and self._fail_on in text:
            raise OSError("no voice today")
        self.spoken.append((text, voice.id, slowly))
        return Sound(b"\0\0" * int(16000 * self._seconds), 16000, 1, 16)


class FakePlayer:
    """Plays in the time the sound lasts; remembers what it was told."""

    def __init__(self, own_voice, stuck=False):
        self.own_voice, self.stuck, self.heard, self.ends, self.closed = own_voice, stuck, [], [], False

    def play(self, samples):
        assert self.own_voice.may_be_heard("pc_audio"), "played before the sources were told"
        begins = max([time.monotonic(), *self.ends])
        self.ends.append(begins + len(samples) / 32000)

    def waiting(self):
        return 1 if self.stuck else sum(end > time.monotonic() for end in self.ends)

    def close(self):
        assert self.own_voice._speaking, "the sources were told too early that it ended"
        self.closed = True


class Bench:
    def __init__(self, stuck=False, no_device=False, **voices):
        self.own_voice, self.voices = OwnVoice(), FakeVoices(**voices)
        self.players, self.changes, self.failures = [], [], []
        self.idle = threading.Event()

        def open_player(sound):
            if no_device:
                raise OSError("no output")
            self.players.append(FakePlayer(self.own_voice, stuck))
            return self.players[-1]

        self.reader = Reader(self.own_voice, self._changed, lambda: self.failures.append(True), self.voices, open_player)

    def _changed(self, key):
        self.changes.append(key)
        (self.idle.set if key is None else self.idle.clear)()

    def wait(self, seconds=5.0):
        assert self.idle.wait(seconds), "it never ended"


def test_a_text_is_read_whole_in_its_language_and_then_the_sources_listen_again():
    bench = Bench(seconds=0.05)
    text = "First sentence. " * 30 + "The end"
    bench.reader.read("a", text, "en", slowly=False)
    bench.wait()
    assert "".join(spoken for spoken, _, _ in bench.voices.spoken) == text and len(bench.voices.spoken) > 1
    assert {(voice, slowly) for _, voice, slowly in bench.voices.spoken} == {("zira", False)}
    assert bench.changes == ["a", "a", None] and bench.players[0].closed and not bench.failures
    assert not bench.own_voice._speaking and bench.own_voice.may_be_heard("microphone")  # only the echo is waited for


def test_slowly_and_chinese():
    bench = Bench()
    bench.reader.read("a", "查一下", "zh-Hans", slowly=True)
    bench.wait()
    assert bench.voices.spoken == [("查一下", "huihui", True)]


def test_stop_ends_it_at_once():
    bench = Bench(seconds=30.0)
    bench.reader.read("a", "A long one.", "en", slowly=False)
    while not (bench.players and bench.players[0].ends):
        time.sleep(0.005)
    began = time.monotonic()
    bench.reader.stop()
    bench.wait()
    assert time.monotonic() - began < 0.3 and bench.players[0].closed and not bench.own_voice._speaking
    assert not bench.failures


def test_another_text_takes_the_place_of_the_first_which_never_says_it_ended():
    bench = Bench(seconds=0.2)
    bench.reader.read("a", "One. " * 100, "en", slowly=False)
    while not (bench.players and bench.players[0].ends):
        time.sleep(0.005)
    bench.reader.read("b", "Two.", "en", slowly=False)
    bench.wait()
    assert [key for key, _ in groupby(bench.changes)] == ["a", "b", None]  # each told again when first heard
    assert [player.closed for player in bench.players] == [True, True]


def test_a_stop_with_nothing_read_does_nothing():
    bench = Bench()
    bench.reader.stop()
    assert bench.changes == []


@pytest.mark.parametrize("trouble", [{"fail_on": "Two"}, {"no_device": True}, {"stuck": True}], ids=str)
def test_a_reading_that_fails_ends_says_so_and_lets_the_sources_listen(trouble, monkeypatch):
    monkeypatch.setattr("realtime_subtitles.speech.reader.STUCK_SECONDS", 0.2)
    bench = Bench(seconds=0.01, **trouble)
    bench.reader.read("a", "One. " * 30 + "Two. " * 30, "en", slowly=False)
    bench.wait()
    assert bench.changes == ["a"] * (1 if "no_device" in trouble else 2) + [None] and bench.failures == [True] and not bench.own_voice._speaking
    assert all(player.closed for player in bench.players)


def test_the_voices_are_looked_up_again_so_an_added_one_works_at_once():
    bench, told = Bench(), threading.Event()
    bench.reader.voices_changed = told.set
    assert bench.reader.voice_for("en") is None  # not looked yet
    bench.reader.refresh()
    assert told.wait(5) and bench.reader.voice_for("en") == ENGLISH and bench.reader.voice_for("ja") is None
    told.clear()
    japanese = Voice("haruka", "Haruka", "ja-JP")
    bench.voices.voices.append(japanese)
    bench.reader.refresh()
    assert told.wait(5) and bench.reader.voice_for("ja") == japanese


def test_the_log_says_when_and_how_but_never_the_text(tmp_path):
    path = log.start_log_file(tmp_path)
    try:
        bench = Bench()
        bench.reader.read("a", "a secret phrase", "en", slowly=True)
        bench.wait()
        bench.reader.close()
    finally:
        log.stop_log_file()
    lines = [line.split(" ", 2)[2] for line in path.read_text(encoding="utf-8").splitlines()]
    assert lines[0].startswith('reading_started language="en" slowly=1 ms=')
    assert lines[1].startswith('reading_ended outcome="finished" ms=') and "secret" not in "".join(lines)


@pytest.mark.parametrize("text", [
    "One. Two! Three? " * 40, "没有空格。" * 300, "x" * 5000, "a, b\n\nc" * 200, "word " * 1000, "Short", "",
])
def test_pieces_lose_nothing_and_none_is_long(text):
    cut = list(pieces(text))
    assert "".join(cut) == text and all(0 < len(piece) <= PIECE for piece in cut)


def test_pieces_end_at_sentences_where_they_can():
    cut = list(pieces("This is a sentence of some length. " * 20))
    assert len(cut) > 1 and all(piece.rstrip().endswith(".") for piece in cut)
