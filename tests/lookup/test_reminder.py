"""When the app reminds of the cards that are due, on made-up days (docs/review-reminder.md F1)."""

from datetime import date, datetime, timedelta

import pytest

from realtime_subtitles.lookup.cards import Card
from realtime_subtitles.lookup.reminder import time_to_remind

DAY = date(2026, 12, 31)
OLD = Card("ubiquitous", "无处不在", "en", "zh-Hans", starred=DAY - timedelta(days=3), due=DAY)
NEW = Card("lighthouse", "灯塔", "en", "zh-Hans", starred=DAY, due=DAY)


def asked(at=15, minute=0, day=DAY, **changed):
    now = datetime(day.year, day.month, day.day, at, minute)
    return time_to_remind(now, **{"on": True, "hour": 12, "running": False, "due": [OLD], "last": None, **changed})


@pytest.mark.parametrize("hour, minute, wanted", [(0, 0, False), (11, 59, False), (12, 0, True), (12, 1, True), (23, 59, True)])
def test_it_waits_for_the_chosen_hour_and_a_later_start_still_reminds(hour, minute, wanted):
    assert asked(hour, minute) is wanted


def test_midnight_and_the_last_hour_can_be_chosen():
    assert asked(0, 0, hour=0) and not asked(22, 59, hour=23) and asked(23, 0, hour=23)


@pytest.mark.parametrize("changed", [{"on": False}, {"running": True}, {"due": []}, {"last": DAY}])
def test_no_reminder_switched_off_in_a_session_with_nothing_due_or_once_done_that_day(changed):
    assert not asked(**changed)


def test_a_card_starred_today_asks_for_none_by_itself():
    assert not asked(due=[NEW]) and asked(due=[NEW, OLD])


def test_the_next_day_reminds_again_across_a_year_s_end_and_after_the_clock_was_set_back():
    assert asked(day=date(2027, 1, 1), last=DAY)
    assert asked(day=DAY, last=date(2027, 1, 1))
