"""The messages under the subtitle window's buttons (offer_bar.py), one at a time, and where they sit.

The lines start below the one that shows. A locked window shows none, as its
buttons could not be clicked.
"""

from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui.offer_bar import OfferBar


class WindowBars:
    def __init__(self, window):
        self._window = window
        self.offer = OfferBar(window)
        self.no_translator = OfferBar(window, t("Open settings"), t("Not now"), stays=True)
        self.microphone_off = OfferBar(window, t("Turn on"), t("OK"), stays=True)
        self._all = (self.offer, self.no_translator, self.microphone_off)
        for bar in self._all:
            bar.gone.connect(window.update)

    def set_look(self, look, font, style: str) -> None:
        for bar in self._all:
            bar.set_look(look, font, style)

    def place(self, left: float, top: float, width: float) -> None:
        for bar in self._all:
            bar.fit(width)
            bar.move(left, top)

    def withdraw(self) -> None:
        for bar in self._all:
            bar.withdraw()

    def asks(self) -> bool:
        return any(not bar.isHidden() for bar in self._all)

    def bottom(self) -> float | None:
        """The lowest edge of what shows; None while nothing does."""
        return max((bar.geometry().bottom() for bar in self._all if not bar.isHidden()), default=None)
