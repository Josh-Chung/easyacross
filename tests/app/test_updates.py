"""When the app looks for a new version, what it says, and when it hands over (app/updates.py), with a made-up GitHub."""

import copy
from datetime import date, timedelta

import pytest

from realtime_subtitles.app.updates import Updates
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.updates import install, signature
from realtime_subtitles.updates.fetch import fetch
from realtime_subtitles.updates.kept import Kept
from realtime_subtitles.updates.releases import LIST
from tests.updates.made_up import KEY, GitHub

READY = "A new version is available: EasyAcross 0.7.0. Click to see what is new."


class World:
    def __init__(self, folder, *versions):
        self.folder, self.github, self.day = folder, GitHub(*versions), date(2027, 1, 12)
        self.settings, self.running, self.said = copy.deepcopy(load_defaults()), False, []
        self.start("0.6.0")

    def start(self, own):
        """The app, started again on the same files; threads run at once."""
        self.updates = Updates(self.settings, Kept(self.folder), own, lambda: self.running, self.say, lambda: self.day,
                               self.github.ask, self.fetch, runner=lambda work: work())
        self.offers, self.opened, self.stopped, self.left, self.waited, self.failed = [], [], [], [], [], []
        for signal, kept in ((self.updates.offer_changed, self.offers), (self.updates.open_asked, self.opened),
                             (self.updates.stopped, self.stopped), (self.updates.waiting, self.waited),
                             (self.updates.check_failed, self.failed)):
            signal.connect(kept.append)
        self.updates.leave.connect(lambda: self.left.append(True))

    def fetch(self, release, folder, progress, cancelled):
        return fetch(release, folder, progress, cancelled, self.github.open, self.github.ask, lambda seconds: None,
                     lambda folder: 10**12)

    def say(self, text):
        self.said.append(text)
        self.updates.said(text)

    def look(self, days=0):
        self.day += timedelta(days=days)
        self.updates.look()

    @property
    def checks(self):
        return self.github.asked.count(LIST)


@pytest.fixture
def world(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(signature, "KEYS", (KEY.public,))
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    return World(tmp_path / "kept", "0.6.0", "0.7.0")


def test_one_request_a_day_and_one_notice_for_a_version_also_after_a_restart(world):
    world.look()
    world.look()
    assert world.checks == 1 and world.said == [READY] and world.offers[-1].version == "0.7.0"
    world.start("0.6.0")
    world.look()
    assert world.checks == 1 and world.said == [READY]
    assert world.updates.offer().version == "0.7.0"  # the tray still has it, without a new request
    world.look(days=1)
    assert world.checks == 2 and world.said == [READY]


def test_with_the_switch_off_or_from_source_nothing_is_asked(world):
    world.settings["updates"]["tell"] = False
    world.look()
    world.settings["updates"]["tell"] = True
    world.start("")
    world.look()
    world.updates.check_now()
    assert world.checks == 0 and world.said == []


def test_a_notice_waits_for_the_session_s_end(world):
    world.running = True
    world.look()
    assert world.said == [] and world.offers[-1].version == "0.7.0"
    world.running = False
    world.updates.session_changed(False)
    assert world.said == [READY]


def test_a_click_opens_the_version_only_while_that_notice_is_the_last(world):
    world.look()
    world.updates.clicked()
    assert [release.version for release in world.opened] == ["0.7.0"]
    world.updates.said("something else")
    world.updates.clicked()
    assert len(world.opened) == 1


def test_a_failed_daily_check_is_silent_and_one_by_the_user_is_not(world):
    world.github.broken = {LIST: OSError("no route")}
    world.look()
    assert world.said == world.failed == []
    world.updates.check_now()
    assert "no route" in world.failed[0]
    world.github.broken = {}
    world.updates.check_now()
    assert world.offers[-1].version == "0.7.0" and world.said == []  # the page shows it already


def test_a_skipped_version_is_not_offered_and_the_next_one_is(world):
    world.look()
    world.updates.skip(world.updates.offer())
    assert world.offers[-1] is None
    world.github.entries = GitHub("0.8.0", "0.7.0").entries
    world.look(days=1)
    assert world.offers[-1].version == "0.8.0"


def test_an_update_downloads_after_the_click_only_and_then_leaves(world):
    world.look()
    assert not install.folder().exists()
    world.updates.install(world.updates.offer())
    assert world.left == [True] and world.stopped == []
    assert Kept(world.folder).version("installing") == "0.7.0"
    world.start("0.7.0")
    world.said.clear()
    world.updates.tell_how_it_went()
    assert world.said == ["EasyAcross was updated to 0.7.0."] and not install.folder().exists()
    world.updates.tell_how_it_went()
    assert len(world.said) == 1


def test_an_update_during_a_session_starts_after_stop_and_can_be_cancelled(world):
    world.look()
    world.running = True
    world.updates.install(world.updates.offer())
    assert len(world.waited) == 1 and world.left == []
    world.updates.cancel()
    world.running = False
    world.updates.session_changed(False)
    assert world.left == [] and world.stopped == [""]
    world.running = True
    world.updates.install(world.updates.offer())
    world.running = False
    world.updates.session_changed(False)
    assert world.left == [True]


def test_an_update_that_did_not_work_is_told_and_offered_again(world):
    world.look()
    world.updates.install(world.updates.offer())
    world.start("0.6.0")  # the installer put the old version back
    world.said.clear()
    world.updates.tell_how_it_went()
    assert "did not work, so EasyAcross is still 0.6.0" in world.said[0]
    assert world.updates.offer().version == "0.7.0"


def test_a_file_that_is_not_ours_never_leaves_the_app(world, monkeypatch):
    world.look()
    monkeypatch.setattr(signature, "KEYS", ())
    world.updates.install(world.updates.offer())
    assert world.left == [] and "not signed" in world.stopped[0] and Kept(world.folder).version("installing") == ""
    monkeypatch.setattr(signature, "KEYS", (KEY.public,))
    world.updates.install(world.updates.offer())  # it can be tried again
    assert world.left == [True]


def test_going_back_copies_the_settings_first_and_the_version_left_is_not_offered(world, tmp_path):
    beside = tmp_path / "roaming" / "RealtimeSubtitles"
    beside.mkdir(parents=True)
    (beside / "settings.json").write_text('{"a": 1}', encoding="utf-8")
    world.start("0.7.0")
    world.look()
    world.updates.install(world.updates.releases[-1])
    assert world.left == [True] and (beside / "before-going-back" / "settings.json").read_text(encoding="utf-8") == '{"a": 1}'
    world.start("0.6.0")
    world.said.clear()
    world.updates.tell_how_it_went()
    world.look(days=1)
    assert world.said == ["EasyAcross is back at 0.6.0."] and world.offers[-1] is None
    world.github.entries = GitHub("0.8.0", "0.7.0", "0.6.0").entries
    world.look(days=1)
    assert world.offers[-1].version == "0.8.0"


def test_when_the_copy_cannot_be_made_nothing_changes(world, monkeypatch):
    def full():
        raise OSError("disk full")

    world.start("0.7.0")
    world.look()
    monkeypatch.setattr(install, "copy_before_going_back", full)
    world.updates.install(world.updates.releases[-1])
    assert world.left == [] and "disk full" in world.stopped[0]
