"""A lookup that begins with a picture of the screen (docs/screen-lookup.md F2, F4-F6)."""

import copy
import queue
import time

import numpy as np
import pytest

from realtime_subtitles.app import gui, screen_text
from realtime_subtitles.app.lookups import (HIDE, NO_TEXT, PRIVATE, READING, SCREEN_FAILED, TOO_LONG, TRANSLATED,
                                            TRANSLATING, Lookups, LookupState)
from realtime_subtitles.app.model_download import ModelNotReady, plan_download
from realtime_subtitles.app.screen_text import ScreenText
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.lookup.screen_reader import Line
from realtime_subtitles.recognition import models
from realtime_subtitles.translation.quota import Usage
from tests.app.test_lookups import CARD, sent, shown_until
from tests.translation.test_translator import StubProvider, log_lines  # noqa: F401 (a fixture)

PICTURE = np.zeros((40, 300, 3), np.uint8)


@pytest.fixture
def make():
    """make(what the picture says, or the error reading it raises) -> (the flow, the shown states, the provider)."""
    made = []

    def make(says, saved=None):
        def read(picture):
            assert picture is PICTURE
            if isinstance(says, Exception):
                raise says
            return says

        shown, provider = queue.Queue(), StubProvider()
        settings = copy.deepcopy(load_defaults())
        settings["lookups"]["save"] = saved is not None
        flow = Lookups(settings, shown.put, Usage(None), read=lambda: pytest.fail("no selection is read here"),
                       provider_for=lambda translator: (provider, ""), key_of=lambda provider: "", run=lambda work: work(),
                       copy_selection=lambda window: pytest.fail("the clipboard is not touched"),
                       save_lookup=lambda folder, *lookup: saved.put(lookup), read_picture=read)
        made.append(flow)
        return flow, shown, provider

    yield make
    for flow in made:
        flow.close()


def test_a_picture_s_text_is_translated_like_a_selection_and_says_where_it_came_from(make):
    flow, shown, provider = make("read this for me")
    flow.look_up_picture(PICTURE)
    states = shown_until(shown, TRANSLATED)
    assert [state.kind for state in states] == [READING, TRANSLATING, TRANSLATED]
    assert all(state.from_screen for state in states) and states[-1].text == "read this for me"
    assert sent(provider) == ["read this for me"]


def test_a_card_number_in_the_picture_is_held_back_until_the_user_chooses(make):
    flow, shown, provider = make(f"my card is {CARD} ok")
    flow.look_up_picture(PICTURE)
    asked = shown_until(shown, PRIVATE)[-1]
    assert sent(provider) == [] and asked.from_screen
    flow.choose(asked.number, HIDE)
    shown_until(shown, TRANSLATED)
    assert sent(provider) and not any(CARD in text for text in sent(provider))


def test_a_long_text_asks_first(make):
    flow, shown, provider = make("word " * 500)
    flow.look_up_picture(PICTURE)
    shown_until(shown, TOO_LONG)
    assert sent(provider) == []


@pytest.mark.parametrize("says, kind", [("", NO_TEXT), (ModelNotReady(models.screen_models()[1], models.default_root(),
                                                                       ["inference.onnx: wrong"]), SCREEN_FAILED),
                                        (MemoryError("no room"), SCREEN_FAILED)])
def test_no_text_or_a_reader_that_fails_is_said_and_sends_nothing(make, says, kind):
    flow, shown, provider = make(says)
    flow.look_up_picture(PICTURE)
    last = shown_until(shown, kind)[-1]
    assert sent(provider) == [] and (kind == NO_TEXT or last.message)


def test_a_corrected_text_is_a_new_lookup_checked_again_and_saved_beside_the_first(make):
    saved = queue.Queue()
    flow, shown, provider = make("rnodern life", saved)
    flow.look_up_picture(PICTURE)
    first = shown_until(shown, TRANSLATED)[-1]
    flow.correct(first.number, "modern life")
    second = shown_until(shown, TRANSLATED)[-1]
    assert second.text == "modern life" and second.number == first.number + 1 and second.from_screen
    assert sent(provider) == ["rnodern life", "modern life"]
    assert [saved.get(timeout=3)[0] for _ in range(2)] == ["rnodern life", "modern life"]

    flow.correct(second.number, f"pay with {CARD}")
    shown_until(shown, PRIVATE)
    assert len(sent(provider)) == 2


def test_only_the_newest_screen_lookup_can_be_corrected(make):
    flow, shown, provider = make("first")
    flow.look_up_picture(PICTURE)
    old = shown_until(shown, TRANSLATED)[-1]
    flow.look_up_picture(PICTURE)
    shown_until(shown, TRANSLATED)
    flow.correct(old.number, "late")
    assert "late" not in sent(provider)


class FakeReader:
    def __init__(self, *lines):
        self.lines = list(lines)

    def read(self, picture):
        return self.lines


def test_the_models_load_once_and_are_let_go_after_the_last_picture(log_lines):
    loaded = []

    def load():
        loaded.append(True)
        return FakeReader(Line("secret words", 0, 0, 120, 20))

    text = ScreenText(load, keep_for=0.2)
    assert [text.read(PICTURE), text.read(PICTURE)] == ["secret words"] * 2 and len(loaded) == 1
    deadline = time.monotonic() + 3
    while text._reader is not None and time.monotonic() < deadline:
        time.sleep(0.02)
    text.read(PICTURE)
    text.close()
    assert len(loaded) == 2
    logged = [line for line in log_lines() if "screen_read" in line]
    assert len(logged) == 3 and "lines=1" in logged[0] and "width=300" in logged[0]
    assert not any("secret" in line for line in log_lines())  # never the text (B1)


def test_a_missing_model_is_named_with_its_finder_and_the_plan_fetches_both(monkeypatch, tmp_path):
    monkeypatch.setattr(models, "models_root", lambda: tmp_path)
    needed = ScreenText().missing()
    assert needed.spec.kind == "text_reader"
    plan = plan_download(needed.spec)
    assert plan.bytes_left == sum(file.size for spec in models.screen_models() for file in spec.files)
    assert [helper.name for helper in plan.helpers] == [models.screen_models()[0].name]
    with pytest.raises(ModelNotReady):
        screen_text.load_reader()


class FakePopup:
    def __init__(self, visible=False):
        self.visible, self.withdrawn = visible, 0

    def isVisible(self):
        return self.visible

    def withdraw(self):
        self.withdrawn += 1


def test_the_popup_is_told_where_the_box_was_and_a_selection_s_popup_is_not():
    from tests.app.test_gui import FakeFlow, FakePopup as Popup

    class Flow(FakeFlow):
        def look_up_picture(self, picture):
            pass

    popup = Popup()
    link = gui.LookupLink(Flow(), popup, pointer=lambda: "pointer", foreground=lambda: 4242, give_focus=lambda window: None)
    link.look_up_picture(PICTURE, "the box")
    link.show(LookupState(1, READING, from_screen=True))
    link.look_up()
    link.show(LookupState(2, READING))
    assert [call for call in popup.calls if call[0] == "open at"] == [("open at", "pointer", "the box"), ("open at", "pointer")]


class FakeBox:
    def __init__(self):
        self.opened = 0

    def open(self):
        self.opened += 1


def test_the_hotkey_offers_the_download_or_closes_the_popup_and_freezes_the_screen(qapp):
    offered, box, popup = [], FakeBox(), FakePopup(visible=True)
    front = [4242]
    link = gui.LookupLink(None, popup, foreground=lambda: front[0], give_focus=offered.append)
    link.look_up_screen(lambda: "the models", offered.append, box)
    assert offered == ["the models"] and popup.withdrawn == 0

    link.look_up_screen(lambda: None, offered.append, box)
    assert popup.withdrawn == 1 and box.opened == 0  # the popup needs a moment to leave the picture
    deadline = time.monotonic() + 2
    while not box.opened and time.monotonic() < deadline:
        qapp.processEvents()
    assert box.opened == 1
    link.give_back()  # cancelled: the keyboard goes back
    assert offered[-1] == 0  # the popup was open: the program it opened for, none in this test
    popup.visible = False
    link.look_up_screen(lambda: None, offered.append, box)
    popup.visible, front[0] = True, 777  # the popup, in front itself
    link.look_up_screen(lambda: None, offered.append, box)
    link.give_back()
    assert offered[-1] == 4242


def test_a_picture_file_is_read_from_the_command_line(qapp, tmp_path, capsys):
    from PySide6.QtGui import QImage

    from realtime_subtitles.app import main
    from tests.lookup.screen_samples import LIGHT, drawn

    not_one = tmp_path / "notes.txt"
    not_one.write_text("words", encoding="utf-8")
    assert main.main(["--read-picture", str(not_one)]) == 1
    if ScreenText().missing():
        pytest.skip("the models that read a screen are not in the data folder")
    pixels = drawn("The old lighthouse keeper", "Segoe UI", 24, 500, LIGHT)
    picture = tmp_path / "words.png"
    assert QImage(pixels.tobytes(), pixels.shape[1], pixels.shape[0], pixels.shape[1] * 3,
                  QImage.Format.Format_BGR888).save(str(picture))
    assert main.main(["--read-picture", str(picture)]) == 0
    assert "The old lighthouse keeper" in capsys.readouterr().out
