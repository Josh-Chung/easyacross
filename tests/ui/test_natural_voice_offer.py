"""The offer of the natural voice, its setting, and its download (docs/natural-voice.md F4, F5)."""

import copy
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Signal

from realtime_subtitles.app.lookups import TRANSLATED, LookupState
from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.app.natural_voice import NOT_DOWNLOADED, READY, TOO_SLOW
from realtime_subtitles.app.read_aloud import HISTORY, POPUP, ReadAloud, connect_natural_voice
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.recognition import models
from realtime_subtitles.speech.english_words import is_for_it
from realtime_subtitles.ui.lookup_popup import LookupPopup
from realtime_subtitles.ui.settings_general import GeneralPage
from tests.ui.test_read_aloud_buttons import FakeReader


class Natural:
    def __init__(self, state=NOT_DOWNLOADED):
        self.on, self.now, self.deleted = True, state, False

    def state(self):
        return self.now

    @staticmethod
    def is_for(text, language):
        return language == "en" and is_for_it(text)

    def reads(self, text, language):
        return self.on and self.now == READY and self.is_for(text, language)

    def missing(self):
        return ModelNotReady(models.voice_model(), models.default_root(), ["model.onnx: missing"]) if self.now == NOT_DOWNLOADED else None

    def prepare(self, text, language):
        pass

    def downloaded(self):
        self.now = READY

    def delete(self):
        self.now, self.deleted = NOT_DOWNLOADED, True
        return True


class Controller(QObject):
    setting_changed = Signal(str, str, object)
    model_needed = Signal(object)
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self.kept, self.needed = [], []
        self.model_needed.connect(self.needed.append)

    def apply_setting(self, section, key, value):
        self.kept.append((section, key, value))
        self.setting_changed.emit(section, key, value)


class Downloads(QObject):
    ready = Signal()


class Bench:
    def __init__(self, state=NOT_DOWNLOADED, refused=False):
        self.natural, self.controller, self.downloads = Natural(state), Controller(), Downloads()
        self.aloud = ReadAloud(None, False, FakeReader, natural=self.natural, refused=refused)
        self.reader = self.aloud._reader
        self.page = GeneralPage(copy.deepcopy(load_defaults()))
        self.page.changed.connect(self.controller.apply_setting)
        self.popup = LookupPopup(copy=lambda text: None, aloud=self.aloud)
        connect_natural_voice(self.natural, self.aloud, self.controller, SimpleNamespace(general=self.page), self.downloads)
        self.look_up("The cat sat.", "en")

    def look_up(self, text, language):
        self.popup.show_state(LookupState(1, TRANSLATED, text, "猫坐着。", language=language, into="zh-Hans"))

    @property
    def offered(self):
        return not self.popup.voice_offer.isHidden()

    def close(self):
        self.popup.close(), self.page.close()


@pytest.fixture
def bench(qapp):
    made = []

    def build(**how):
        made.append(Bench(**how))
        return made[-1]

    yield build
    for one in made:
        one.close()


def test_the_first_english_reading_reads_and_offers_once(bench):
    one = bench()
    assert not one.offered
    one.popup.show()
    one.popup.read_translation.click()  # Chinese
    assert not one.offered
    one.popup.read_selected.click()
    assert one.offered and len(one.reader.read_texts) == 2 and "360 MB" in one.popup.voice_offer.line.words
    one.popup.hide()
    assert not one.offered
    one.reader.end()
    one.popup.read_selected.click()
    assert not one.offered  # once each run; closing was no answer
    assert one.controller.kept == [] and one.controller.needed == []  # nothing downloaded, nothing kept


def test_the_offer_stands_apart_and_says_what_each_button_does(bench):
    """Josh, 2027-01-02: a line in the color of the text that was read was not clear."""
    one = bench()
    one.popup.read_selected.click()
    offer = one.popup.voice_offer
    assert "border:" in offer.styleSheet() and offer.question.text().endswith("?")
    assert all(fact in offer.line.words for fact in ("free", "once", "without internet"))
    assert offer.download.text() == "Download voice..." and offer.no.text() == "Don't ask again"
    assert "Settings" in offer.no.toolTip() == offer.no.accessibleDescription()


def test_no_is_kept_and_nothing_is_asked_again(bench):
    one = bench()
    one.popup.read_selected.click()
    one.popup.voice_offer.no.click()
    assert not one.offered and one.controller.kept == [("lookups", "natural_voice_refused", True)]
    again = bench(refused=True)
    again.popup.read_selected.click()
    assert not again.offered and again.reader.read_texts


def test_download_opens_the_app_s_own_download(bench):
    one = bench()
    one.popup.read_selected.click()
    one.popup.voice_offer.download.click()
    assert [needed.spec.kind for needed in one.controller.needed] == ["voice"] and not one.offered
    one.downloads.ready.emit()
    assert one.natural.now == READY and one.page.voice_download_button.isHidden()


@pytest.mark.parametrize("how, text, language", [({"state": READY}, "Hi", "en"), ({"state": TOO_SLOW}, "Hi", "en"),
                                                 ({}, "先 review 一下", "en"), ({}, "Bonjour", "fr")])
def test_no_offer_where_it_would_not_help(bench, how, text, language):
    one = bench(**how)
    one.look_up(text, language)
    one.popup.read_selected.click()
    assert not one.offered


def test_without_a_windows_voice_the_button_offers_it_and_then_reads(bench):
    one = bench()
    one.reader.installed = []
    one.reader.refresh()
    button = one.popup.read_selected
    assert button.isEnabled()
    button.click()
    assert one.offered and one.reader.read_texts == []
    one.popup.hide()
    button.click()
    assert one.offered  # it is the only way to hear it, so every click says so
    one.downloads.ready.emit()
    button.click()
    assert one.reader.read_texts and button.isEnabled()
    one.reader.end()
    one.natural.now = NOT_DOWNLOADED
    one.controller.apply_setting("lookups", "natural_voice_refused", True)
    assert not button.isEnabled()


def test_the_setting_turns_it_off_and_on_and_says_its_state(bench):
    one = bench(refused=True)
    box = one.page.natural_voice_box
    assert box.isChecked() and "Not downloaded" in one.page.voice_state.words and one.page.voice_delete_button.isHidden()
    box.setChecked(False)
    assert not one.natural.on
    one.popup.read_selected.click()
    assert not one.offered
    box.setChecked(True)
    assert one.natural.on and not one.aloud.refused and ("lookups", "natural_voice_refused", False) in one.controller.kept
    one.natural.now = TOO_SLOW
    one.reader.end()
    assert "could not keep up" in one.page.voice_state.words
    one.page.voice_download_button.click()
    assert one.controller.needed == []  # it is there already


def test_delete_asks_first(bench, qapp):
    one = bench(state=READY)
    one.page.voice_delete_button.click()
    assert not one.natural.deleted
    question = next(found for found in qapp.topLevelWidgets() if type(found).__name__ == "ResetQuestion" and found.isVisible())
    question.restore_button.click()
    assert one.natural.deleted and "Not downloaded" in one.page.voice_state.words


def test_the_history_window_shows_it_for_its_own_readings_only(bench):
    one = bench()
    shown = []
    one.aloud.voice_offered.connect(shown.append)
    one.aloud.toggle((HISTORY, 1), "The cat.", "en")
    assert shown == [HISTORY] and not one.offered and POPUP not in shown
