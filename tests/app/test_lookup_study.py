"""The study: this run's lookups, the daily files and the cards, joined under Save lookups (docs/lookup-study.md)."""

from datetime import datetime, timedelta

import pytest

from realtime_subtitles.app.lookup_study import LookupStudy
from realtime_subtitles.lookup.cards import FILE
from realtime_subtitles.lookup.history import Lookup, LookupHistory
from realtime_subtitles.output.lookups_file import LookupsFile

SECRET = "4111 1111 1111 1111"


@pytest.fixture
def made(qapp, tmp_path):
    """(study, history, settings, folders): the files are read at once, or later through study.later."""
    chosen, default, cards = tmp_path / "chosen", tmp_path / "default", tmp_path / "cards"
    chosen.mkdir()
    settings = {"lookups": {"save": True}, "save_folder": {"path": str(chosen)}}
    history = LookupHistory(changed=lambda: study.lookups_changed.emit())
    study = LookupStudy(settings, history, default, cards, run=lambda work: work())
    study.told, study.changes = [], []
    study.failed.connect(study.told.append)
    study.lookups_changed.connect(lambda: study.changes.append(len(study.lookups())))

    def turn_on():
        settings["lookups"]["save"] = True
        study.setting_changed("lookups", "save", True)

    study.turn_on_asked.connect(turn_on)
    return study, history, settings, (chosen, default, cards)


def yesterday(folder, text="old", translation="旧"):
    LookupsFile(folder, now=lambda: datetime.now() - timedelta(days=1)).add(folder, text, translation)


def lookup(text="word", translation="词", hidden=()):
    return Lookup(datetime.now(), text, translation, "en", "zh-Hans", hidden)


def test_this_run_s_lookups_come_first_then_the_saved_ones_of_both_folders(made):
    study, history, _, (chosen, default, _) = made
    yesterday(chosen)
    yesterday(default, "in the default folder", "默认")
    history.add("new", "新")
    study.load()
    assert [one.text for one in study.lookups()][0] == "new" and len(study.lookups()) == 3 and not study.loading


def test_with_save_lookups_off_only_this_run_s_show_and_no_file_is_read_or_written(made):
    study, history, settings, (chosen, _, cards) = made
    yesterday(chosen)
    study.toggle(lookup())
    settings["lookups"]["save"] = False
    study.setting_changed("lookups", "save", False)
    history.add("new", "新")
    kept = (cards / FILE).read_bytes()
    study.load()
    assert [one.text for one in study.lookups()] == ["new"]
    assert study.cards() == study.due() == [] and not study.starred(lookup())
    assert (cards / FILE).read_bytes() == kept  # not shown, and not deleted
    settings["lookups"]["save"] = True
    study.setting_changed("lookups", "save", True)
    assert len(study.lookups()) == 2 and study.starred(lookup())


def test_another_save_folder_shows_its_own_lookups_and_a_late_answer_for_the_old_one_is_dropped(made, tmp_path):
    study, _, settings, (chosen, _, _) = made
    yesterday(chosen)
    waiting = []
    study._run = waiting.append
    study.load()
    settings["save_folder"]["path"] = str(tmp_path / "other")
    (tmp_path / "other").mkdir()
    yesterday(tmp_path / "other", "other", "别")
    study.setting_changed("save_folder", "path", settings["save_folder"]["path"])
    for work in reversed(waiting):  # the old folder's reading ends last
        work()
    assert [one.text for one in study.lookups()] == ["other"]


def test_opening_again_with_nothing_new_rebuilds_nothing(made):
    study, _, _, (chosen, _, _) = made
    yesterday(chosen)
    study.load()
    study.load()
    assert study.changes == [1]


def test_a_star_keeps_the_lookup_with_its_languages_and_a_second_click_takes_it_away(made):
    study, *_ = made
    study.toggle(lookup())
    [card] = study.cards()
    assert (card.text, card.translation, card.language, card.into) == ("word", "词", "en", "zh-Hans")
    study.toggle(lookup())
    assert study.cards() == []


def test_a_star_taken_away_by_a_slip_comes_back_with_its_dates(made):
    study, *_ = made
    study.toggle(lookup())
    study.answer(study.due()[0], True)
    study.toggle(lookup())
    study.toggle(lookup())
    assert study.cards()[0].step == 1 and study.due() == []


def test_turn_on_and_star_stars_even_one_that_had_a_star(made):
    study, _, settings, _ = made
    study.toggle(lookup())
    settings["lookups"]["save"] = False
    study.turn_on_and_star(lookup())
    assert settings["lookups"]["save"] and study.starred(lookup())


def test_the_hidden_part_is_on_no_card(made):
    study, _, _, (*_, cards) = made
    private = lookup(f"pay with {SECRET}", f"用 {SECRET} 付款", hidden=(SECRET,))
    study.toggle(private)
    assert study.starred(private) and all(SECRET.encode() not in path.read_bytes() for path in cards.iterdir())


def test_a_card_that_cannot_be_saved_is_told_and_does_not_hold(made, monkeypatch):
    study, *_ = made

    def full(*args):
        raise OSError("disk full")

    monkeypatch.setattr("realtime_subtitles.lookup.cards.os.fsync", full)
    study.toggle(lookup())
    assert not study.starred(lookup()) and len(study.told) == 1


def test_a_damaged_file_of_cards_is_told(made):
    study, _, _, (*_, cards) = made
    cards.mkdir()
    (cards / FILE).write_text("{", encoding="utf-8")
    assert study.cards() == [] and "damaged" in study.told[0]
