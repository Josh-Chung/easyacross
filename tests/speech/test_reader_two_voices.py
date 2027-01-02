"""English by the natural voice, and by Windows' where that cannot say a word (docs/natural-voice.md F3)."""

import threading
import time

import pytest

from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.speech import reader as reader_module
from realtime_subtitles.speech.reader import Reader
from realtime_subtitles.speech.voices import Sound, Voice


class Natural:
    """Says every word but Kubernetes; each call notes what was asked."""

    def __init__(self, reads=True, making=0.0, lasts=0.05, fail_on=""):
        self._reads, self.making, self.lasts, self.fail_on = reads, making, lasts, fail_on
        self.said, self.slow_told, self.well_told, self.spelled, self.speaking = [], 0, 0, [], threading.Event()

    def reads(self, text, language):
        return self._reads and language == "en"

    def sounds(self, sentence, spell_unknown):
        self.spelled.append(spell_unknown)
        return sentence if spell_unknown or "Kubernetes" not in sentence else None

    def speak(self, saying, ahead):
        first, _, saying.rest = saying.rest.partition(", ")
        sounds = first + "," if saying.rest else first
        self.speaking.set()
        if self.fail_on and self.fail_on in sounds:
            raise OSError("no natural voice today")
        time.sleep(min(self.making, 2.0))
        self.said.append((sounds, saying.slowly))
        return Sound(b"\1\0" * int(24000 * self.lasts), 24000, 1, 16), self.making

    def kept_up(self, well):
        self.slow_told += not well
        self.well_told += well


class Windows:
    def __init__(self, english=True):
        self.english, self.said = english, []

    def installed(self):
        return [Voice("zira", "Zira", "en-US")] if self.english else [], "zira"

    def speak(self, text, voice, slowly):
        self.said.append(text)
        return Sound(b"\2\0" * 800, 16000, 1, 16)


class Player:
    def __init__(self, order, sound):
        self.order, self.rate, self.end, self.closed_early = order, sound.rate, 0.0, False

    def play(self, samples):
        self.order.append("natural" if samples[0] == 1 else "windows")
        self.end = max(self.end, time.monotonic()) + len(samples) / 2 / self.rate

    def waiting(self):
        return int(time.monotonic() < self.end)

    def close(self):
        self.closed_early = self.waiting() > 0


def read(text, natural, windows=None, language="en", stop_when=None):
    windows, order, players, ended, failures = windows or Windows(), [], [], threading.Event(), []
    voice = OwnVoice()

    def open_player(sound):
        players.append(Player(order, sound))
        return players[-1]

    reader = Reader(voice, lambda key: key is None and ended.set(), lambda: failures.append(1), windows, open_player, natural)
    reader.read("a", text, language, False)
    took = None
    if stop_when is not None:
        assert stop_when.wait(5)
        began = time.monotonic()
        reader.stop()
        assert ended.wait(5)
        took = time.monotonic() - began
    assert ended.wait(10) and not voice._speaking and not voice._coming
    return order, windows.said, players, failures, took


def test_english_is_read_by_the_natural_voice_part_by_part():
    natural = Natural()
    order, by_windows, players, failures, _ = read("One, two. Three.", natural)
    assert [said for said, _ in natural.said] == ["One,", "two. ", "Three."] and by_windows == [] and failures == []
    assert len(players) == 1 and players[0].rate == 24000


def test_it_says_when_it_is_first_heard():
    natural, told = Natural(making=0.3), []
    reader = Reader(OwnVoice(), lambda key: told.append((key, reader.silent)), lambda: None, Windows(), lambda sound: Player([], sound),
                    natural)
    reader.read("a", "One, two.", "en", False)
    assert natural.speaking.wait(5) and reader.silent
    reader._thread.join(10)
    assert told == [("a", True), ("a", False), (None, False)]


def test_a_sentence_it_cannot_say_goes_whole_to_windows_in_its_place():
    natural = Natural()
    order, by_windows, players, failures, _ = read("First one. Kubernetes, and more. Last one.", natural)
    assert order == ["natural", "windows", "natural"] and by_windows == ["Kubernetes, and more. "] and failures == []
    assert [player.rate for player in players] == [24000, 16000, 24000] and not any(player.closed_early for player in players)


def test_when_it_fails_windows_reads_from_that_sentence_on():
    natural = Natural(fail_on="Two")
    order, by_windows, _, failures, _ = read("One. Two. Three.", natural)
    assert order[0] == "natural" and "".join(by_windows) == "Two. Three." and failures == []


@pytest.mark.parametrize("language, reads", [("zh-Hans", True), ("en", False)])
def test_other_languages_and_a_voice_not_ready_are_as_before(language, reads):
    natural, windows = Natural(reads=reads), Windows()
    windows.installed = lambda: ([Voice("v", "V", "zh-CN"), Voice("zira", "Zira", "en-US")], "zira")
    order, by_windows, _, failures, _ = read("你好。", natural, windows, language)
    assert by_windows == ["你好。"] and natural.said == [] and failures == []


def test_without_a_windows_voice_it_reads_everything_and_spells_what_it_does_not_know():
    natural = Natural()
    order, by_windows, _, failures, _ = read("First. Kubernetes.", natural, Windows(english=False))
    assert set(order) == {"natural"} and natural.spelled == [True, True] and by_windows == [] and failures == []


@pytest.mark.parametrize("making, told", [(0.5, (1, 0)), (0.2, (0, 1))])
def test_the_silence_heard_tells_whether_it_kept_up_and_the_voice_stays_the_same(monkeypatch, making, told):
    monkeypatch.setattr(reader_module, "SILENCE_SECONDS", 0.6)
    natural = Natural(making=making, lasts=0.1)  # each sound takes longer to make than it lasts, both times
    order, by_windows, _, failures, _ = read("One. Two. Three.", natural)
    assert order == ["natural"] * 3 and by_windows == [] and failures == []
    assert (natural.slow_told, natural.well_told) == told


def test_what_is_heard_again_from_memory_is_not_judged():
    natural = Natural(making=0.0)
    read("One. Two.", natural)
    assert (natural.slow_told, natural.well_told) == (0, 0)


def test_when_nothing_is_heard_for_too_long_windows_reads_it_all(monkeypatch):
    monkeypatch.setattr(reader_module, "FIRST_PATIENCE_SECONDS", 0.2)
    natural = Natural(making=1.0)
    order, by_windows, _, failures, _ = read("One. Two.", natural)
    assert set(order) == {"windows"} and "".join(by_windows) == "One. Two." and natural.slow_told == 1 and failures == []


def test_a_silence_in_the_middle_is_not_waited_out_either(monkeypatch):
    monkeypatch.setattr(reader_module, "PATIENCE_SECONDS", 0.3)
    natural = Natural()
    speak = natural.speak

    def slower_each_time(saying, ahead):
        natural.making = 1.5 if natural.said else 0.0
        return speak(saying, ahead)

    natural.speak = slower_each_time
    order, by_windows, _, failures, _ = read("One, two. Three.", natural)
    assert order[0] == "natural" and "".join(by_windows) == "One, two. Three." and failures == []  # twice rather than never


def test_without_a_windows_voice_it_is_waited_for(monkeypatch):
    monkeypatch.setattr(reader_module, "FIRST_PATIENCE_SECONDS", 0.1)
    order, _, _, failures, _ = read("One.", Natural(making=0.4), Windows(english=False))
    assert order == ["natural"] and failures == []


def test_a_stop_while_it_is_still_making_sound_is_at_once():
    natural = Natural(making=1.5)
    *_, failures, took = read("One. Two.", natural, stop_when=natural.speaking)
    assert took < 0.3 and failures == []
