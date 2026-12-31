"""Larger text in the app's windows, for who asked Windows for it (usability.md UX10).

Every text grows by as many points as the body text does, so large text grows
by a smaller share than small text, as Windows' own does. It grows only as far
as the largest windows still fit the screen: a button past its edge would be
worse than smaller letters. Subtitles have a size of their own in Settings.
Read once, before any window is built.
"""

from realtime_subtitles.ui import tokens

_points = 0


def follow(scale: float, room: tuple[int, int]) -> None:
    """scale: what the user asked Windows for; room: the screen's work area, in pixels at 100% scaling."""
    global _points
    fits = min(have / need for have, need in zip(room, tokens.LARGEST_WINDOW))
    _points = max(0, int(tokens.TYPE_SIZES["size_body"] * (min(scale, fits) - 1)))


def added_points() -> int:
    return _points
