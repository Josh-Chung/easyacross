"""When to remind of the cards that are due (docs/review-reminder.md F1). Qt-free, and the clock is handed in."""

from datetime import date, datetime
from typing import Iterable

from realtime_subtitles.lookup.cards import Card


def time_to_remind(now: datetime, on: bool, hour: int, running: bool, due: Iterable[Card], last: date | None) -> bool:
    """last: the last day with a reminder or an answered card, which ends that day's need for one.

    A card starred today asks for none by itself: it has only just been seen."""
    today = now.date()
    return on and not running and now.hour >= hour and last != today and any(card.starred != today for card in due)
