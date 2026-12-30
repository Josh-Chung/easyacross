"""The update window and the Updates page: what they show and what each click asks (docs/app-updates.md F6, F7)."""

import copy
import json

import pytest
from PySide6.QtCore import Qt

from realtime_subtitles.infra import wording
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.ui.settings_updates import UpdatesPage
from realtime_subtitles.ui.tray import Tray
from realtime_subtitles.ui.update_window import UpdateWindow
from realtime_subtitles.updates.releases import read_list
from tests.ui.test_interface_language import english_left, shown_texts
from tests.updates.made_up import entry

RELEASES = read_list(json.dumps([entry(version) for version in ("0.6.0", "0.7.0", "0.8.0")]).encode())
NEW, MIDDLE, OLD = RELEASES


@pytest.fixture
def window(qapp):
    made = UpdateWindow("0.7.0")
    made.asked = []
    made.install_asked.connect(lambda release: made.asked.append(("install", release.version)))
    made.cancel_asked.connect(lambda: made.asked.append("cancel"))
    made.skip_asked.connect(lambda release: made.asked.append(("skip", release.version)))
    made.page_asked.connect(lambda page: made.asked.append(page))
    yield made
    made.close()


def test_a_newer_version_shows_what_is_new_and_waits_for_the_click(window):
    window.open(NEW, RELEASES, offered=True)
    assert window.version.text().startswith("0.8.0") and window.in_use.text() == "0.7.0"
    assert window.notes.text().startswith("• Faster 0.8.0.") and "0.7.0" not in window.notes.text()
    assert window.notes.label.textFormat() == Qt.TextFormat.PlainText
    assert window.heading.text() == "Update to 0.8.0" and all(fact.isHidden() for fact in window.going_back) and not window.skip.isHidden() and window.bar.isHidden() and window.asked == []
    window.update_button.click()
    assert window.asked == [("install", "0.8.0")] and not window.update_button.isEnabled() and not window.bar.isHidden()
    window.show_progress(500, 1000)
    assert window.bar.value() == 500
    window.show_waiting(NEW)
    assert "after you press Stop" in window.status.text()


def test_several_missed_versions_show_what_is_new_in_each(qapp):
    window = UpdateWindow("0.6.0")
    window.open(NEW, RELEASES, offered=True)
    text = window.notes.text()
    assert text.index("0.8.0\n• Faster 0.8.0") < text.index("0.7.0\n• Faster 0.7.0") and "Faster 0.6.0" not in text
    window.close()


def test_an_older_version_says_what_may_not_work_and_the_way_back_and_cannot_be_skipped(window):
    window.open(OLD, RELEASES, offered=False)
    assert window.heading.text() == "Go back to 0.6.0" and window.skip.isHidden()
    assert [fact.text() for fact in window.going_back] == [
        "Settings and cards that you changed in 0.7.0", "Your keys and saved files",
        "A copy of your settings, presets and cards, in before-going-back", "Update to 0.7.0 again at any time"]
    assert not any(fact.isHidden() for fact in window.going_back) and "Your settings" not in window.status.text()
    assert window.update_button.text() == "Go back to 0.6.0" and window.later.text() == "Cancel"
    assert window.notes.text().startswith("• Faster 0.6.0.")


def test_later_and_skip_close_it_and_closing_stops_a_download(window):
    window.open(NEW, RELEASES, offered=True)
    window.later.click()
    assert window.isHidden() and window.asked == []
    window.open(NEW, RELEASES, offered=True)
    window.skip.click()
    assert window.isHidden() and window.asked == [("skip", "0.8.0")]
    window.open(NEW, RELEASES, offered=True)
    window.update_button.click()
    window.later.click()
    assert window.asked[-1] == "cancel" and window.isVisible()
    window.show_stopped("")
    assert window.update_button.isEnabled() and "Nothing was changed" in window.status.text()
    window.update_button.click()
    window.close()
    assert window.asked[-1] == "cancel"


def test_while_one_downloads_another_does_not_take_its_place(window):
    window.open(NEW, RELEASES, offered=True)
    window.update_button.click()
    window.open(OLD, RELEASES, offered=False)
    assert window.version.text().startswith("0.8.0")
    window.show_stopped("why")
    assert "why" in window.status.text()


def test_the_page_opened_is_the_project_s_own(window):
    window.open(NEW, RELEASES, offered=True)
    window.page_button.click()
    assert window.asked == ["https://github.com/Josh-Chung/easyacross/releases/tag/v0.8.0"]


@pytest.mark.parametrize("language", ["zh_Hans", "zh_Hant"])
def test_in_chinese_the_notes_are_the_chinese_ones(qapp, language):
    wording.use(language)
    window = UpdateWindow("0.7.0")
    window.open(NEW, RELEASES, offered=True)
    assert window.notes.text().startswith("• 更快 0.8.0")
    window.close()


def test_the_page_lists_the_versions_and_opens_the_chosen_one(qapp):
    page, asked = UpdatesPage(copy.deepcopy(load_defaults()), "0.7.0"), []
    page.version_asked.connect(lambda release: asked.append(release.version))
    assert not page.versions.isEnabled() and page.open_button.isHidden()
    page.show_versions(RELEASES)
    items = [page.versions.itemText(place) for place in range(page.versions.count())]
    assert [item.split()[0] for item in items] == ["0.8.0", "0.7.0", "0.6.0"]
    assert "newest" in items[0] and "in use" in items[1] and "Faster 0.7.0" in page.notes.text()
    assert page.versions.currentIndex() == 1 and page.open_button.isHidden()  # the one in use
    page.versions.setCurrentIndex(0)
    page.open_button.click()
    page.versions.setCurrentIndex(2)
    assert page.open_button.text() == "Go back..." and "Faster 0.6.0" in page.notes.text()
    page.open_button.click()
    assert asked == ["0.8.0", "0.6.0"]
    page.show_versions(RELEASES)
    assert page.versions.currentIndex() == 2


def test_the_page_says_how_a_check_went(qapp):
    page, changes = UpdatesPage(copy.deepcopy(load_defaults()), "0.7.0"), []
    page.changed.connect(lambda *change: changes.append(change))
    assert page.state.text() == "EasyAcross" and page.update_button.isHidden()  # nothing asked yet, nothing claimed
    page.show_checking(True)
    assert not page.check_button.isEnabled() and page.check_button.text() == "Checking..."
    page.show_versions(RELEASES)
    page.show_checking(False)
    assert page.check_button.isEnabled() and page.state.text() == "Update available: 0.8.0"
    assert page.update_button.text() == "Update to 0.8.0..." and not page.update_button.isHidden()
    asked = []
    page.version_asked.connect(lambda release: asked.append(release.version))
    page.versions.setCurrentIndex(2)
    page.update_button.click()  # always the newest, whatever the list shows
    assert asked == ["0.8.0"]
    page.show_versions(RELEASES[1:])
    page.show_checking(False)
    assert page.state.text() == "You have the newest version" and page.update_button.isHidden()
    assert "You use 0.7.0. Checked at" in page.detail.text()
    page.show_checking(False)
    page.show_problem("no internet")
    assert "no internet" in page.warning.text() and page.state.text() == "EasyAcross" and "Checked" not in page.detail.text()
    page.tell_box.click()
    assert changes == [("updates", "tell", False)]
    source = UpdatesPage(copy.deepcopy(load_defaults()))
    source.show_versions(RELEASES)
    assert source.open_button.isHidden() and not source.check_button.isEnabled()


def test_the_tray_has_the_update_only_while_one_waits(qapp):
    tray, asked = Tray(), []
    tray.update_asked.connect(lambda: asked.append(True))
    line = tray._update
    assert not line.isVisible()
    tray.set_update("0.8.0")
    assert line.isVisible() and line.text() == "Update to 0.8.0..."
    line.trigger()
    assert asked == [True]
    tray.set_update("")
    assert not line.isVisible()


@pytest.mark.parametrize("language", ["zh_Hans", "zh_Hant"])
def test_no_english_is_left_in_any_state(qapp, language):
    wording.use(language)
    names, window = ["GitHub", "before-going-back"], UpdateWindow("0.7.0")
    for release in (NEW, OLD):
        window.open(release, RELEASES, offered=True)
        assert english_left([window.windowTitle(), *shown_texts(window)], names) == []
        window.update_button.click()
        window.show_progress(1, 2)
        assert english_left(shown_texts(window), names) == []
        window.show_waiting(release)
        assert english_left(shown_texts(window), names) == []
        window.show_stopped("")
        assert english_left(shown_texts(window), names) == []
    window.close()
    page = UpdatesPage(copy.deepcopy(load_defaults()), "0.7.0")
    assert english_left(shown_texts(page), names) == []
    page.show_versions(RELEASES)
    page.versions.setCurrentIndex(2)
    page.show_checking(False)
    assert english_left(shown_texts(page), names) == []
    assert english_left(shown_texts(UpdatesPage(copy.deepcopy(load_defaults()))), names) == []
