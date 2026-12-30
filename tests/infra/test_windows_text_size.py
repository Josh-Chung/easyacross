"""The text size a user asked Windows for (infra/windows_text_size.py)."""

import winreg

import pytest
from comtypes import COMError

from realtime_subtitles.infra.windows_text_size import _ask_windows, text_scale


def test_windows_itself_answers():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Accessibility") as key:
            asked = winreg.QueryValueEx(key, "TextScaleFactor")[0] / 100  # where Windows is seen to keep it
    except FileNotFoundError:
        asked = 1.0
    assert _ask_windows() == pytest.approx(asked)


@pytest.mark.parametrize("said, taken", [(1.0, 1.0), (1.5, 1.5), (2.25, 2.25), (9.0, 2.25), (0.0, 1.0)])
def test_only_a_size_that_windows_offers_is_taken(said, taken):
    assert text_scale(lambda: said) == taken


@pytest.mark.parametrize("error", [OSError("no such class"), COMError(-1, "no such interface", None)])
def test_no_answer_leaves_the_text_as_it_is(error):
    def ask():
        raise error
    assert text_scale(ask) == 1.0
