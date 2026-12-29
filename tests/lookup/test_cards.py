"""Cards: starred lookups and their spaced repetition (docs/lookup-study.md F4)."""

import json
import subprocess
import sys
from datetime import date, timedelta

import pytest

from realtime_subtitles.lookup.cards import COPY, FILE, Cards


class Clock:
    def __init__(self, day=date(2026, 12, 30)):
        self.day = day

    def __call__(self):
        return self.day


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def cards(tmp_path, clock):
    return Cards(tmp_path, today=clock)


def test_a_star_makes_a_card_that_is_due_today_and_is_there_after_a_restart(cards, tmp_path, clock):
    cards.star("a lighthouse", "灯塔", "en", "zh-Hans")
    again = Cards(tmp_path, today=clock)
    [card] = again.due()
    assert (card.text, card.translation, card.language, card.into, card.starred) == ("a lighthouse", "灯塔", "en", "zh-Hans", clock.day)
    assert again.starred("a  lighthouse\n") and not again.starred("lighthouse")
    again.unstar("a lighthouse")
    assert Cards(tmp_path, today=clock).all() == []


@pytest.mark.parametrize("start", [date(2026, 12, 30), date(2027, 2, 27), date(2028, 2, 28)])  # year's end, February, leap year
def test_got_it_brings_it_back_after_1_3_7_14_and_30_days_then_no_more(tmp_path, start):
    clock = Clock(start)
    cards = Cards(tmp_path, today=clock)
    cards.star("word", "词")
    for days in (1, 3, 7, 14, 30):
        [card] = cards.due()
        cards.answer(card, known=True)
        clock.day += timedelta(days=days - 1)
        assert cards.due() == []
        clock.day += timedelta(days=1)
    cards.answer(cards.due()[0], known=True)
    clock.day += timedelta(days=3650)
    assert cards.due() == [] and cards.starred("word")  # learned; the star stays


@pytest.mark.parametrize("known_before", range(6))
def test_again_starts_from_one_day_at_any_step(cards, clock, known_before):
    cards.star("word", "词")
    for _ in range(known_before):
        cards.answer(cards.due()[0], known=True)
        clock.day += timedelta(days=30)
    cards.answer(cards.due()[0], known=False)
    assert cards.due() == []
    clock.day += timedelta(days=1)
    cards.answer(cards.due()[0], known=True)
    clock.day += timedelta(days=1)
    assert len(cards.due()) == 1


def test_a_clock_set_back_loses_nothing(cards, clock):
    cards.star("word", "词")
    cards.answer(cards.due()[0], known=True)
    clock.day -= timedelta(days=400)
    assert cards.due() == [] and cards.starred("word")
    clock.day += timedelta(days=401)
    assert len(cards.due()) == 1


def test_the_longest_overdue_comes_first(cards, clock):
    for word in ("a", "b", "c"):
        cards.star(word, word)
        clock.day += timedelta(days=1)
    assert [card.text for card in cards.due()] == ["a", "b", "c"]
    assert [card.text for card in cards.all()] == ["c", "b", "a"]  # the newest star first


def test_the_same_text_twice_is_one_card_with_the_newer_translation_and_its_dates(cards, clock):
    cards.star("word", "词", "en", "zh-Hans")
    cards.answer(cards.due()[0], known=True)
    cards.star(" word\n", "mot", "en", "fr")
    [card] = cards.all()
    assert (card.translation, card.into, card.step, card.due) == ("mot", "fr", 1, clock.day + timedelta(days=1))


def test_a_part_the_user_hid_is_in_no_file(cards, tmp_path):
    secret = "4111 1111 1111 1111"
    cards.star(f"my card {secret}", f"我的卡 {secret}", hidden=(secret,))
    cards.star("another", "另一个")
    assert cards.starred(f"my card {secret}", (secret,))
    assert all(secret.encode() not in path.read_bytes() for path in tmp_path.iterdir())
    assert "[hidden]" in cards.all()[1].text


@pytest.mark.parametrize("damage", ["", "{", "[]", '{"cards": [{"text": "x"}]}', '{"cards": 5}',
                                    '{"version": 1, "cards": [{"text": 1, "translation": "", "language": "", "into": "", '
                                    '"starred": "2026-12-30", "due": null, "step": 0}]}'])
def test_a_damaged_file_is_set_aside_and_the_copy_used(cards, tmp_path, clock, damage):
    cards.star("first", "一")
    cards.star("second", "二")
    (tmp_path / FILE).write_text(damage, encoding="utf-8")
    told = []
    again = Cards(tmp_path, today=clock, damaged=lambda: told.append(True))
    assert [card.text for card in again.all()] == ["first"] and told == [True]
    [aside] = tmp_path.glob("lookup_cards.damaged-*")
    assert aside.read_text(encoding="utf-8") == damage
    again.star("third", "三")
    assert [card.text for card in Cards(tmp_path, today=clock).all()] == ["third", "first"]


def test_a_file_that_cannot_be_read_now_is_not_taken_for_empty(cards, tmp_path, clock, monkeypatch):
    cards.star("word", "词")
    kept, real = (tmp_path / FILE).read_bytes(), type(tmp_path).read_text

    def held(path, **how):
        raise PermissionError("held by another program")

    again = Cards(tmp_path, today=clock)
    monkeypatch.setattr(type(tmp_path), "read_text", held)
    with pytest.raises(OSError):
        again.star("other", "其他")
    monkeypatch.setattr(type(tmp_path), "read_text", real)
    assert (tmp_path / FILE).read_bytes() == kept and again.starred("word")


def test_a_change_that_cannot_be_written_does_not_hold(cards, monkeypatch):
    cards.star("word", "词")

    def full(*args):
        raise OSError("disk full")

    monkeypatch.setattr("realtime_subtitles.lookup.cards.os.fsync", full)
    with pytest.raises(OSError):
        cards.unstar("word")
    assert cards.starred("word")


def test_closed_by_force_at_any_step_the_cards_are_the_old_or_the_new(tmp_path):
    child = """
import os, sys
from pathlib import Path
from realtime_subtitles.lookup import cards
kept, stop, seen = cards.Cards(Path(sys.argv[1])), int(sys.argv[2]), [0]
kept.star("old", "旧")
def counted(real):
    def step(*args, **how):
        seen[0] += 1
        if seen[0] > stop: os._exit(9)
        return real(*args, **how)
    return step
cards.os.fsync, cards.os.replace = counted(os.fsync), counted(os.replace)
kept.star("new", "新")
"""
    for stop in range(4):  # before the flush, before each of the two moves, after both
        folder = tmp_path / str(stop)
        folder.mkdir()
        code = subprocess.run([sys.executable, "-c", child, str(folder), str(stop)]).returncode
        assert code == (0 if stop == 3 else 9)
        texts = [card.text for card in Cards(folder).all()]
        assert texts == (["new", "old"] if stop == 3 else ["old"])


def test_forget_all_leaves_nothing_on_the_disk(cards, tmp_path, clock):
    cards.star("first", "一")
    cards.star("second", "二")
    (tmp_path / FILE).write_text("damaged", encoding="utf-8")
    (tmp_path / "settings.json").write_text("{}", encoding="utf-8")
    again = Cards(tmp_path, today=clock)
    again.all()
    again.forget_all()
    assert [path.name for path in tmp_path.iterdir()] == ["settings.json"] and again.all() == []


def test_the_file_is_plain_json_with_chinese_as_typed(cards, tmp_path):
    cards.star("a lighthouse", "灯塔")
    cards.star("b", "乙")
    raw = (tmp_path / FILE).read_bytes()
    assert "灯塔" in raw.decode("utf-8") and b"\r" not in raw and json.loads(raw)["version"] == 1
    assert (tmp_path / COPY).exists()
