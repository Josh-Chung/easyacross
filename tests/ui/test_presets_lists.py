"""Where presets are picked and changed: the lists and the Settings page (issue #10, docs/presets.md F4 and F5)."""

import copy

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from realtime_subtitles.app.presets import SETTINGS, Preset, Shown, values_now
from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.translation.quota import Usage
from realtime_subtitles.ui.presets_menu import PresetsMenu
from realtime_subtitles.ui.settings_window import SettingsWindow
from tests.app.test_reset import another
from tests.ui.test_settings_window import NoKeys, QuietMeter

PLAIN = values_now(load_defaults())
TWO = (Preset("French film", {**PLAIN, ("languages", "pc_audio"): "fr"}), Preset("Q&A", PLAIN))


def entries(menu):
    return [action.text() for action in menu.actions() if not action.isSeparator()]


@pytest.mark.parametrize("plain", [False, True])
def test_the_list_marks_what_holds_and_only_asks(qapp, plain):
    menu, asked = PresetsMenu(plain=plain), []
    menu.picked.connect(asked.append)
    menu.back_asked.connect(lambda: asked.append("back"))
    menu.edit_asked.connect(lambda: asked.append("edit"))
    assert entries(menu) == ["Save or edit presets..."]  # none yet

    def marked():
        return [action.text() for action in menu.actions() if action.isChecked() or not action.icon().isNull()]

    menu.show_presets(Shown(TWO, frozenset({"Q&A"}), back=True))
    assert entries(menu) == ["French film", "Q&&A", "Back to previous settings", "Save or edit presets..."]
    assert marked() == ["Q&&A"]  # shown as Q&A: no shortcut
    for action in [action for action in menu.actions() if not action.isSeparator()]:
        action.trigger()
    assert asked == ["French film", "Q&A", "back", "edit"] and marked() == ["Q&&A"]  # the app has not answered


@pytest.fixture
def opened(qapp):
    settings = copy.deepcopy(load_defaults())
    window = SettingsWindow(settings, list_devices=lambda: [], meter=QuietMeter(), keys=NoKeys(), usage=lambda: Usage(None))
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.settings, window.asked = settings, []
    for name in ("save_asked", "rename_asked"):
        getattr(window.presets, name).connect(lambda *what, name=name: window.asked.append((name, *what)))
    for name in ("update_preset_asked", "delete_preset_asked"):
        getattr(window, name).connect(lambda *what, name=name: window.asked.append((name, *what)))
    window.presets.show_presets(Shown(TWO, frozenset({"Q&A"})))
    window.open_presets()
    yield window
    window.close()


def test_the_list_opens_this_page(opened):
    assert opened.pages[opened.page_list.currentRow()] is opened.presets and opened.isVisible()
    assert opened.page_list.currentItem().text() == "Presets"


def test_a_name_is_asked_for_once_and_a_refused_one_says_why(opened):
    page = opened.presets
    assert not page.save_button.isEnabled()
    page.name_field.setText("french film")
    page.save_button.click()
    assert opened.asked == [] and "already a preset" in page.save_problem.text()
    page.name_field.setText("  Songs ")
    assert page.save_problem.isHidden()
    QTest.keyClick(page.name_field, Qt.Key.Key_Return)
    assert opened.asked == [("save_asked", "Songs")] and page.name_field.text()  # kept until it is saved
    page.show_presets(Shown((*TWO, Preset("Songs", PLAIN))))
    assert page.name_field.text() == "" and len(page.rows) == 3


def test_a_change_elsewhere_keeps_a_name_being_typed(opened):
    page = opened.presets
    row = page.rows[0]
    row.rename_button.click()
    row.field.setText("Film")
    page.show_presets(Shown(TWO, frozenset({"French film"})))
    assert page.rows[0] is row and row.currentIndex() == 1 and row.field.text() == "Film"
    assert not row.update_button.isEnabled() and page.rows[1].update_button.isEnabled()  # gray while it holds


def test_enter_renames_and_esc_leaves_the_name(opened):
    page = opened.presets
    row = page.rows[0]
    row.rename_button.click()
    row.field.setText("q&a")
    QTest.keyClick(row.field, Qt.Key.Key_Return)
    assert opened.asked == [] and "already a preset" in page.rename_problem.text()
    QTest.keyClick(row.field, Qt.Key.Key_Escape)
    assert row.currentIndex() == 0 and opened.asked == [] and page.rename_problem.isHidden()
    row.rename_button.click()
    assert row.field.text() == "French film"
    row.field.setText("Film")
    row.save_button.click()
    assert opened.asked == [("rename_asked", "French film", "Film")]


def words(question):
    return [label.text() for label in question.findChildren(QLabel)]


def test_update_shows_what_changes_and_asks_first(opened):
    opened.settings["window"]["line_pairs"] = 5
    opened.presets.rows[0].update_button.click()
    said = words(opened.question)
    assert any(text.startswith("French  →  ") for text in said)
    assert "3  →  5" in said and opened.question.cancel_button.isDefault()
    opened.question.cancel_button.click()
    assert opened.asked == []
    opened.presets.rows[0].update_button.click()
    opened.question.restore_button.click()
    assert opened.asked == [("update_preset_asked", "French film")]


def test_update_can_name_every_setting(opened):
    opened.presets.show_presets(Shown((Preset("All", {name: another(name) for name in SETTINGS}),)))
    opened.presets.rows[0].update_button.click()
    assert sum("  →  " in text for text in words(opened.question)) == len(SETTINGS)


def test_delete_asks_first_and_esc_says_no(opened):
    row = opened.presets.rows[1]
    row.delete_button.click()
    assert any("Delete the preset Q&A?" in text for text in words(opened.question))
    QTest.keyClick(opened.question, Qt.Key.Key_Escape)
    assert opened.asked == []
    row.delete_button.click()
    opened.question.restore_button.click()
    assert opened.asked == [("delete_preset_asked", "Q&A")]


def test_the_full_reset_s_question_says_presets_stay(opened):
    opened.settings["window"]["line_pairs"] = 5
    opened.reflect("window", "line_pairs", 5)
    opened.reset_all_button.click()
    assert any("your presets" in text for text in words(opened.question))
