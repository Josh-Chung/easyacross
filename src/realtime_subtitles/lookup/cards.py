"""The cards: starred lookups, learned by spaced repetition (docs/lookup-study.md F4).

A card comes back 1, 3, 7, 14 and 30 days after it was known, so it is asked
again about when it would be forgotten; known once more after that, it is
learned. Not known, it starts again tomorrow.

One JSON file beside the settings. Each change writes a new file whole, which
then takes the old one's place; the one before stays as a copy. So a crash
leaves the old cards or the new ones, never none. A damaged file is set aside,
and the copy is used. A file that cannot be read just now (held by another
program) raises OSError and is left as it is: taken for empty, it would be
written over. A change that cannot be written raises OSError and does not hold.

GUI thread only. The caller asks only while Save lookups is on (B1).
"""

import json
import os
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from realtime_subtitles.infra.log import log_event
from realtime_subtitles.output.lookups_file import masked

DAYS = (1, 3, 7, 14, 30)  # Josh, 2026-12-29
FILE, COPY, DAMAGED = "lookup_cards.json", "lookup_cards.bak", "lookup_cards.damaged-{number}.json"
BEFORE_GOING_BACK = "before-going-back"  # the folder with the copy made before an older version (docs/app-updates.md F8)
_VERSION = 1


@dataclass(frozen=True)
class Card:
    """A starred lookup and where its learning stands."""

    text: str
    translation: str
    language: str  # the one text is in, "": not known; both to read them aloud
    into: str
    starred: date
    due: date | None  # None: learned
    step: int = 0  # how many of DAYS it has been through


def _key(text: str) -> str:
    """Texts that differ only in spaces and line breaks are one card."""
    return " ".join(text.split())


def answered(card: Card, known: bool, today: date) -> Card:
    """The card after Got it (known) or Again."""
    if not known:
        return replace(card, step=0, due=today + timedelta(days=1))
    if card.step == len(DAYS):
        return replace(card, due=None)
    return replace(card, step=card.step + 1, due=today + timedelta(days=DAYS[card.step]))


def _written(cards: dict[str, Card]) -> str:
    return json.dumps({"version": _VERSION, "cards": [asdict(card) for card in cards.values()]}, ensure_ascii=False,
                      indent=1, default=date.isoformat) + "\n"


def _read(path: Path) -> dict[str, Card]:
    """The cards in this file; raises ValueError when it does not hold cards."""
    try:
        cards = [Card(**{**kept, "starred": date.fromisoformat(kept["starred"]),
                         "due": date.fromisoformat(kept["due"]) if kept["due"] is not None else None})
                 for kept in json.loads(path.read_text(encoding="utf-8"))["cards"]]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"not a cards file: {type(error).__name__}") from error
    for card in cards:
        if not (isinstance(card.text, str) and isinstance(card.translation, str) and isinstance(card.language, str)
                and isinstance(card.into, str) and type(card.step) is int and 0 <= card.step <= len(DAYS)):
            raise ValueError("not a cards file: a card's own values")
    return {_key(card.text): card for card in cards}


class Cards:
    """damaged() is called when a damaged file was set aside, so the user is told."""

    def __init__(self, folder: Path, today: Callable[[], date] = date.today, damaged: Callable[[], None] = lambda: None):
        self._folder, self._today, self._damaged = folder, today, damaged
        self._cards: dict[str, Card] | None = None  # not read yet
        self._unstarred: dict[str, Card] = {}  # in memory: a star taken away by a slip comes back with its dates

    def all(self) -> list[Card]:
        """Every card, the newest star first."""
        return list(reversed(self._loaded().values()))

    def starred(self, text: str, hidden: tuple[str, ...] = ()) -> bool:
        """hidden: the private parts the user hid, which no card holds."""
        return _key(masked(text, hidden)) in self._loaded()

    def star(self, text: str, translation: str, language: str = "", into: str = "", hidden: tuple[str, ...] = ()) -> None:
        """A new card, due today; a text that has one keeps its dates and gets this translation."""
        text, translation = masked(text, hidden), masked(translation, hidden)
        today, cards = self._today(), dict(self._loaded())
        card = cards.get(_key(text)) or self._unstarred.get(_key(text)) or Card(text, translation, language, into, starred=today, due=today)
        cards[_key(text)] = replace(card, translation=translation, language=language, into=into)
        self._keep(cards)

    def unstar(self, text: str, hidden: tuple[str, ...] = ()) -> None:
        cards = dict(self._loaded())
        if card := cards.pop(_key(masked(text, hidden)), None):
            self._keep(cards)
            self._unstarred[_key(card.text)] = card

    def due(self) -> list[Card]:
        """The cards to review today, the longest overdue first."""
        today = self._today()
        return sorted((card for card in self._loaded().values() if card.due and card.due <= today),
                      key=lambda card: card.due)

    def answer(self, card: Card, known: bool) -> None:
        """Got it (known) or Again; a card whose star was taken away meanwhile is left alone."""
        cards = dict(self._loaded())
        if _key(card.text) in cards:
            cards[_key(card.text)] = answered(cards[_key(card.text)], known, self._today())
            self._keep(cards)

    def forget_all(self) -> None:
        """Every card is deleted from the disk, the copies and what was set aside too."""
        for path in (self._folder / FILE, self._folder / COPY, self._folder / BEFORE_GOING_BACK / FILE,
                     *self._folder.glob(DAMAGED.format(number="*"))):
            path.unlink(missing_ok=True)
        self._cards, self._unstarred = {}, {}

    def _loaded(self) -> dict[str, Card]:
        if self._cards is None:
            self._cards = self._load()
        return self._cards

    def _load(self) -> dict[str, Card]:
        for path in (self._folder / FILE, self._folder / COPY):  # no file but a copy: closed between the two moves
            try:
                return _read(path)
            except FileNotFoundError:
                continue
            except ValueError:
                number = 1
                while (aside := self._folder / DAMAGED.format(number=number)).exists():
                    number += 1
                os.replace(path, aside)
                log_event("cards_damaged")
                self._damaged()
        return {}

    def _keep(self, cards: dict[str, Card]) -> None:
        path, new = self._folder / FILE, self._folder / (FILE + ".tmp")
        self._folder.mkdir(parents=True, exist_ok=True)
        with open(new, "w", encoding="utf-8", newline="\n") as file:
            file.write(_written(cards))
            file.flush()
            os.fsync(file.fileno())  # on the disk before it takes the old one's place
        if path.exists():
            os.replace(path, self._folder / COPY)
        os.replace(new, path)
        self._cards = cards
