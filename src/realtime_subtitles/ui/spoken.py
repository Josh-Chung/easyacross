"""What the windows tell a screen reader beyond each control's own name (usability.md UX10).

A control says its name, then what it is for: the pattern of the Hide button,
which Josh found clear by ear (2026-12-31). A message that appears by itself
is announced, once, though its numbers go on counting. The subtitle lines are
painted, so they are given as text, to be read when asked for. They are never
announced: read aloud, they would talk over what is being listened to.
"""

import re

from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent
from PySide6.QtWidgets import QWidget


def _tell(widget: QWidget, words: str) -> None:
    QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(widget, words))


class Announcer:
    """Says a widget's new messages, for a widget that shows them."""

    def __init__(self, widget: QWidget):
        self._widget, self._last = widget, set()

    def say(self, messages: list[str]) -> None:
        """These show now; one that showed before, with other numbers or not, is not said again."""
        now = {re.sub(r"\d+", "", message): message for message in messages if message}
        if self._widget.isVisible():
            for shape, message in now.items():
                if shape not in self._last:
                    _tell(self._widget, message)
        self._last = set(now)


def lines(rows, tags: dict[str, str]) -> str:
    """The rows as shown, one after the other: the source, the words, the translation."""
    return "\n".join(" ".join(filter(None, (f"{tags.get(row.source, row.source)}:", row.original, row.translation)))
                     for row in rows)


class SubtitleWords:
    """The subtitle window's lines and messages."""

    def __init__(self, layer: QWidget):
        self._layer, self._announcer = layer, Announcer(layer)

    def tell(self, model, tags: dict[str, str]) -> None:
        self._layer.setAccessibleName(lines(model.rows(), tags))
        self._announcer.say(model.messages())
