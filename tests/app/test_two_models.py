"""Two languages at once: two large models together, or the lighter one for both (Settings Contract row 26, PRD F16)."""

import copy
import queue

import pytest

from realtime_subtitles.app import gui, live, two_models
from realtime_subtitles.app.speech_models import SpeechModels
from realtime_subtitles.app.two_models import ACCURATE, AUTOMATIC, LIGHTER, Heard, hearing, heavy, wants_lighter
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO
from tests.app.test_changing_languages import Listening, choosing  # noqa: F401
from tests.app.test_controller import app, settle  # noqa: F401
from tests.app.test_gui import Speech
from tests.app.test_live import Idle
from tests.app.test_speech_models import loads, ready  # noqa: F401

GB = 2**30
MANY, PARAKEET = models.for_spoken(DETECT)[0].key, models.for_spoken("fr")[0].key


def speaking(pc, microphone, choice=LIGHTER, pc_on=True, microphone_on=True) -> dict:
    settings = copy.deepcopy(load_defaults())
    settings["languages"].update(pc_audio=pc, microphone=microphone)
    settings["sources"].update(pc_audio=pc_on, microphone=microphone_on)
    settings["speech_models"]["two_at_once"] = choice
    return settings


@pytest.mark.parametrize("pc, microphone, expected", [
    ("fr", "ja", True), ("ko", "de", True), ("fr", "en", True), (DETECT, "fr", True),
    ("fr", EN_ZH, False), ("ja", "en", False), ("ja", EN_ZH, False), ("fr", "de", False), ("ar", "en", False)])
def test_only_a_parakeet_language_beside_another_large_model_is_a_heavy_mix(pc, microphone, expected):
    assert heavy(speaking(pc, microphone)) is expected


def test_a_source_that_is_off_makes_no_mix_heavy():
    settings = speaking("fr", "ja", microphone_on=False)
    assert not heavy(settings) and hearing(settings) == {PC_AUDIO: Heard("fr", False)}


def test_the_lighter_way_gives_both_sources_the_one_model_and_only_in_a_heavy_mix():
    assert hearing(speaking("fr", "ja")) == {PC_AUDIO: Heard("fr", True), MICROPHONE: Heard("ja", True)}
    assert hearing(speaking("fr", "ja", ACCURATE)) == {PC_AUDIO: Heard("fr", False), MICROPHONE: Heard("ja", False)}
    assert hearing(speaking("fr", EN_ZH)) == {PC_AUDIO: Heard("fr", False), MICROPHONE: Heard(EN_ZH, False)}
    assert models.for_spoken("fr", lighter=True)[0].key == models.for_spoken("ja", lighter=True)[0].key == MANY
    assert models.for_spoken("fr", lighter=True)[1] == "fr"  # still told what is spoken
    assert models.for_spoken(EN_ZH, lighter=True) == models.for_spoken(EN_ZH)  # that model hears Chinese poorly


@pytest.mark.parametrize("choice, memory, expected", [
    (AUTOMATIC, 7.8 * GB, True), (AUTOMATIC, 8 * GB, True), (AUTOMATIC, 11.9 * GB, False), (AUTOMATIC, 15.9 * GB, False),
    (ACCURATE, 4 * GB, False), (LIGHTER, 64 * GB, True)])
def test_automatic_goes_by_the_pc_s_memory_and_a_choice_goes_before_it(monkeypatch, choice, memory, expected):
    monkeypatch.setattr(two_models, "installed_memory", lambda: round(memory))
    assert wants_lighter(speaking("fr", "ja", choice)) is expected


def test_the_default_is_automatic_and_this_pc_s_memory_can_be_read():
    assert load_defaults()["speech_models"]["two_at_once"] == AUTOMATIC
    assert GB < two_models.installed_memory() < 2**44


# The live session


@pytest.fixture
def session_of(monkeypatch):
    for name, stand_in in (("Session", Listening), ("AudioHost", Idle), ("DeviceMonitor", Idle)):
        monkeypatch.setattr(live, name, stand_in)

    def make(settings):
        released = []
        made = live.LiveSession(settings, lambda source, spoken, lighter: (source, spoken, lighter), queue.Queue(),
                                release=released.append)
        made.released, inner = released, made._session
        inner.start_source = lambda plan: (inner.sources.append(plan.source), inner.changed.append(("on", plan.make_engine())))
        inner.stop_source = inner.sources.remove
        return made

    return make


def test_the_choice_changes_both_sources_at_once_and_back(session_of):
    session = session_of(speaking("fr", "ja", ACCURATE))
    assert session._session.engines == [(PC_AUDIO, "fr", False), (MICROPHONE, "ja", False)]
    session.set_two_at_once(LIGHTER)
    session.set_two_at_once(LIGHTER)  # chosen again: nothing changes
    session.set_two_at_once(ACCURATE)
    assert [engine for _, engine in session._session.changed] == [
        (PC_AUDIO, "fr", True), (MICROPHONE, "ja", True), (PC_AUDIO, "fr", False), (MICROPHONE, "ja", False)]


def test_the_choice_changes_nothing_in_a_mix_that_is_not_heavy(session_of):
    session = session_of(speaking("fr", EN_ZH, ACCURATE))
    session.set_two_at_once(LIGHTER)
    assert session._session.changed == []


def test_a_language_that_makes_the_mix_heavy_moves_the_other_source_too(session_of):
    session = session_of(speaking("fr", EN_ZH))
    session.set_language(MICROPHONE, "ja")
    assert session._session.changed == [(PC_AUDIO, (PC_AUDIO, "fr", True)), (MICROPHONE, (MICROPHONE, "ja", True))]
    session.set_language(MICROPHONE, EN_ZH)
    assert session._session.changed[2:] == [(PC_AUDIO, (PC_AUDIO, "fr", False)), (MICROPHONE, (MICROPHONE, EN_ZH, False))]


def test_muting_the_microphone_reloads_nothing_and_switching_it_on_again_neither(session_of):
    session = session_of(speaking("fr", "ja"))
    session.stop_source(MICROPHONE)
    session.start_source(MICROPHONE)
    assert session._session.changed == [("on", (MICROPHONE, "ja", True))]


def test_a_source_switched_on_into_a_heavy_mix_moves_the_other_one_first(session_of):
    session = session_of(speaking("fr", "ja", microphone_on=False))
    assert session._session.engines == [(PC_AUDIO, "fr", False)]
    session.start_source(MICROPHONE)
    assert session._session.changed == [(PC_AUDIO, (PC_AUDIO, "fr", True)), ("on", (MICROPHONE, "ja", True))]


def test_the_lighter_way_keeps_no_model_for_a_source_that_is_off(session_of):
    session = session_of(speaking("fr", "ja", pc_on=False))
    assert PC_AUDIO in session.released
    assert session_of(speaking("fr", "ja", ACCURATE, pc_on=False)).released == []


def test_a_released_source_s_model_leaves_unless_the_other_one_uses_it(loads):  # noqa: F811
    speech = ready()
    speech.engine(PC_AUDIO, "fr").result(2)
    speech.engine(MICROPHONE, "ja").result(2)
    speech.release(PC_AUDIO)
    speech.release(PC_AUDIO)  # nothing left to release
    assert list(speech._makers) == [(models.for_spoken("ja")[0].key, "ja")]
    assert speech.engine(PC_AUDIO, "fr", True).result(2) == (MANY, PC_AUDIO, "fr")


# The controller and a Start


def test_a_start_asks_for_the_lighter_model_when_it_is_not_here(monkeypatch, tmp_path):
    monkeypatch.setattr(gui, "LiveSession", lambda *args, **kwargs: pytest.fail("a session was made"))
    speech, asked = Speech(), []
    speech.missing = lambda spoken, lighter=False: asked.append((spoken, lighter))
    monkeypatch.setattr(gui, "provider_for", lambda translator: (_ for _ in ()).throw(InterruptedError))
    with pytest.raises(InterruptedError):  # past the check: nothing was missing
        gui.session_maker(queue.Queue(), speech, tmp_path, None)(speaking("fr", "ja"), print)
    assert asked == [("fr", True), ("ja", True)]


def test_the_choice_reaches_a_running_session_and_is_kept(choosing, qapp):  # noqa: F811
    choosing.disk.gone.clear()
    choosing.start()
    choosing.apply_setting("speech_models", "two_at_once", LIGHTER)
    settle(choosing, qapp)
    assert choosing.sessions.log[-1] == ("set_two_at_once", LIGHTER, 1)
    assert choosing.saved[-1] == ("speech_models", "two_at_once", LIGHTER)


def test_the_lighter_choice_waits_for_its_model_s_download(choosing, qapp):  # noqa: F811
    choosing.disk.gone = {MANY}
    choosing.settings["languages"].update(pc_audio="fr", microphone="ja")
    choosing.settings["speech_models"]["two_at_once"] = ACCURATE
    choosing.start()
    choosing.apply_setting("speech_models", "two_at_once", LIGHTER)
    settle(choosing, qapp)
    assert [needed.spec.key for needed in choosing.asked] == [MANY]
    assert choosing.settings["speech_models"]["two_at_once"] == ACCURATE and choosing.sessions.log == [("start", 1)]
    choosing.disk.gone.clear()
    choosing.model_ready()
    settle(choosing, qapp)
    assert choosing.sessions.log[-1] == ("set_two_at_once", LIGHTER, 1)


def test_a_language_that_makes_the_mix_heavy_waits_for_the_lighter_model_not_its_own(choosing):  # noqa: F811
    choosing.disk.gone = {MANY, PARAKEET}
    choosing.settings["languages"].update(pc_audio="ja", microphone=EN_ZH)
    choosing.settings["speech_models"]["two_at_once"] = LIGHTER
    choosing.apply_setting("languages", MICROPHONE, "fr")
    assert [needed.spec.key for needed in choosing.asked] == [MANY]


@pytest.mark.parametrize("load, short", [(89, False), (90, True), (100, True)])
def test_the_pc_is_short_of_memory_from_nine_tenths_in_use(monkeypatch, load, short):
    status = two_models._MemoryStatus()
    status.dwMemoryLoad = load
    monkeypatch.setattr(two_models, "_memory", lambda: status)
    assert two_models.short_of_memory() is short
