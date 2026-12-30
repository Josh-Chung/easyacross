"""The daily notice that cards are due and their number in the tray, with a made-up clock (docs/review-reminder.md F2, F3)."""

import copy
from datetime import datetime, timedelta

import pytest

from realtime_subtitles.app.lookup_study import LookupStudy
from realtime_subtitles.app.review_reminder import ReviewReminder
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.infra.told import Told
from realtime_subtitles.lookup.cards import Cards
from realtime_subtitles.lookup.history import LookupHistory


class World:
    """A reminder over real cards in a folder of its own; the clock, the session and the tray are the test's."""

    def __init__(self, folder):
        self.folder, self.now, self.running, self.said = folder, datetime(2026, 12, 28, 9, 0), False, []
        self.settings = copy.deepcopy(load_defaults())
        self.settings["lookups"]["save"] = True
        self.start()

    def start(self):
        """The app, started again on the same files."""
        self.cards = Cards(self.folder, today=lambda: self.now.date())
        self.study = LookupStudy(self.settings, LookupHistory(), self.folder, self.folder, run=lambda work: None, cards=self.cards)
        self.reminder = ReviewReminder(self.settings, self.study, Told(self.folder), lambda: self.running, self.say,
                                       now=lambda: self.now)
        self.counts, self.asked = [], []
        self.reminder.due_changed.connect(self.counts.append)
        self.reminder.review_asked.connect(lambda: self.asked.append(True))

    def say(self, text):
        self.said.append(text)
        self.reminder.said(text)

    def at(self, days=0, hour=12):
        self.now = datetime(2026, 12, 28, hour, 0) + timedelta(days=days)
        self.reminder.look()
        return self.said


@pytest.fixture
def world(qapp, tmp_path):
    made = World(tmp_path)
    for text in ("ubiquitous", "a well-kept secret"):
        made.cards.star(text, "译文")
    return made


def test_one_notice_a_day_from_the_hour_on_also_after_a_restart(world):
    assert world.at(1, hour=11) == [] and world.counts[-1] == 2  # the tray does not wait for the hour
    assert world.at(1) == ["2 cards are due today. Click to review."]
    world.at(1, hour=15)
    world.start()
    assert len(world.at(1, hour=16)) == 1
    assert len(world.at(2, hour=11)) == 1 and len(world.at(2)) == 2


def test_the_notice_holds_no_text_of_a_card(world):
    world.at(1)
    assert not any(word in world.said[0] for word in ("ubiquitous", "secret", "译文"))
    assert "ubiquitous" not in (world.folder / "review_reminder.json").read_text(encoding="utf-8")


def test_an_answer_ends_the_day_s_need_and_changes_the_number(world):
    world.now = datetime(2026, 12, 29, 9, 0)
    world.study.answer(world.study.due()[0], True)
    assert world.counts[-1] == 1 and world.at(1) == []
    assert world.at(2) == ["2 cards are due today. Click to review."]  # that one again, a day on, and the one left


def test_in_a_session_it_waits_until_the_stop(world):
    world.reminder._begin()
    world.running = True
    assert world.at(1) == []
    world.running = False
    world.reminder.session_changed(False)
    assert len(world.said) == 1
    world.reminder.stop()


def test_none_with_save_lookups_off_switched_off_or_no_card(world):
    world.settings["lookups"]["save"] = False
    assert world.at(1) == [] and world.counts[-1] == 0
    world.settings["lookups"].update(save=True, remind=False)
    assert world.at(1) == [] and world.counts[-1] == 2  # the tray's number does not depend on the switch
    world.settings["lookups"]["remind"] = True
    world.study.forget_all()
    assert world.at(1) == [] and world.counts[-1] == 0


def test_a_click_opens_the_review_only_while_it_is_the_last_notice(world):
    world.reminder.clicked()
    world.at(1)
    assert world.asked == []
    world.reminder.clicked()
    assert world.asked == [True]
    world.reminder.said("Saving the transcript applies from the next session.")
    world.reminder.clicked()
    assert world.asked == [True]


def test_it_looks_by_itself_once_started(world, qapp, monkeypatch):
    from PySide6.QtTest import QTest

    from realtime_subtitles.app import review_reminder

    monkeypatch.setattr(review_reminder, "FIRST_LOOK_MS", 10)
    monkeypatch.setattr(review_reminder, "LOOK_MS", 20)
    world.now = datetime(2026, 12, 29, 11, 59)
    world.reminder.start()
    QTest.qWait(60)
    assert world.said == []
    world.now = datetime(2026, 12, 29, 12, 0)
    QTest.qWait(80)
    world.reminder.stop()
    assert len(world.said) == 1
