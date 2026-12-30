"""What the app has told its user already, in one small file beside the settings (docs/review-reminder.md F1, F7).

It holds the last day cards were reminded of or reviewed, and that the Hide
button's notice was shown: dates and names of the app's own, never a text of
the user's (B1). A lost or damaged file means one more notice, nothing worse.
"""

import json
import os
from datetime import date
from pathlib import Path

FILE = "review_reminder.json"
CARDS, HIDE = "last_card_day", "hide_explained"


class Told:
    def __init__(self, folder: Path):
        self._path = folder / FILE
        self._kept: dict = {}
        try:
            kept = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self._kept = kept if isinstance(kept, dict) else {}

    def card_day(self) -> date | None:
        """The last day cards were reminded of or reviewed."""
        try:
            return date.fromisoformat(self._kept.get(CARDS))
        except (TypeError, ValueError):
            return None

    def set_card_day(self, day: date) -> None:
        if self.card_day() != day:
            self._keep(CARDS, day.isoformat())

    def explain_hide(self) -> bool:
        """Whether the Hide button's notice is still to be shown; asked, it counts as shown."""
        if self._kept.get(HIDE) is True:
            return False
        self._keep(HIDE, True)
        return True

    def _keep(self, name: str, value) -> None:
        self._kept[name] = value
        temporary = self._path.with_name(self._path.name + ".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(self._kept, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary, self._path)
        except OSError:  # held or full: it holds for this run
            pass
