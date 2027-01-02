"""The settings window: one page per kind of setting, picked from a list on the left.

It saves nothing itself. Every change leaves as one signal, (section, key,
value), for the controller to save and apply; a change made elsewhere (the
tray) comes back through reflect(), so an open window never shows a stale
switch. Closing it hides it; the next open shows it as it was.

Each page ends with Restore defaults, and General with Reset all settings...
(issue #9): they ask first (reset_question.py), and are gray while there is
nothing to put back. The Presets page has no defaults (issue #10); its
Update and Delete ask in the same window.
"""

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QPushButton, QScrollArea, QStackedWidget, QWidget

from realtime_subtitles.app import presets, reset
from realtime_subtitles.audio.devices import list_wasapi_devices
from realtime_subtitles.infra.wording import t
from realtime_subtitles.ui import theme
from realtime_subtitles.ui.reset_question import ResetQuestion
from realtime_subtitles.ui.settings_general import GeneralPage
from realtime_subtitles.ui.settings_languages import LanguagesPage
from realtime_subtitles.ui.settings_look import LookPage
from realtime_subtitles.ui.settings_parts import Page, settings_font, style_sheet
from realtime_subtitles.ui.settings_presets import PresetsPage
from realtime_subtitles.ui.settings_saving import SavingPage
from realtime_subtitles.ui.settings_sources import SourcesPage
from realtime_subtitles.ui.settings_translation import TranslationPage
from realtime_subtitles.ui.settings_updates import UpdatesPage
from realtime_subtitles.ui.tray import APP_NAME, app_icon


class SettingsWindow(QWidget):
    changed = Signal(str, str, object)
    restart_asked = Signal()  # the General page's Restart now
    reset_asked = Signal(object, object)  # Restore clicked: the settings, None for every one, and each one's name
    update_preset_asked = Signal(str)  # Update clicked, and again in its question
    delete_preset_asked = Signal(str)

    def __init__(self, settings: dict, pick_color: Callable | None = None, pick_folder: Callable | None = None,
                 list_devices: Callable | None = None, meter=None, keys=None, usage: Callable | None = None, startup=None,
                 version: str = ""):
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle(t("Settings - {app}", app=APP_NAME))
        self.setWindowIcon(app_icon())
        self.setStyleSheet(style_sheet())
        self.general = self._general = GeneralPage(settings, startup)
        self._general.restart_asked.connect(self.restart_asked)
        sources = SourcesPage(settings, list_devices or list_wasapi_devices, meter)
        self._settings = settings  # the app's own, so the buttons and the question see what holds now
        self.models_folder = (languages := LanguagesPage(settings, pick_folder)).folder
        self._languages = languages
        self.presets = PresetsPage()
        self.presets.update_asked.connect(self._ask_to_update)
        self.presets.delete_asked.connect(self._ask_to_delete)
        self.updates = UpdatesPage(settings, version)
        self._translation = TranslationPage(settings, keys, usage)
        self.pages: list[Page] = [LookPage(settings["window"], pick_color), sources, languages,
                                  self.presets, self._translation, SavingPage(settings, pick_folder),
                                  self.updates, self._general]
        self.reset_all_button = QPushButton(t("Reset all settings..."))
        self.reset_all_button.clicked.connect(self._ask_to_reset_all)
        for page in self._resettable():
            if page is self._general:
                page.end_with_defaults(t("Restore defaults puts back the settings on this page. Reset all settings puts back "
                                         "every page and the subtitle window's place and size. Both show what will change "
                                         "and ask first."), self.reset_all_button)
            else:
                page.end_with_defaults(t("Puts back the settings on this page. It shows what will change and asks first."))
            page.restore_button.clicked.connect(lambda checked=False, page=page: self._ask_to_restore(page))
        self.question: ResetQuestion | None = None  # the one last asked
        self._show_resets()
        space = theme.layout()
        self.page_list, self._stack = QListWidget(), QStackedWidget()
        self.page_list.setFont(settings_font("body"))
        self.page_list.setAccessibleName(t("Pages"))
        for page in self.pages:
            self.page_list.addItem(page.title)
            scroller = QScrollArea()
            scroller.setWidget(page)
            scroller.setWidgetResizable(True)
            scroller.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Tab goes from control to control, and the page follows
            scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self._stack.addWidget(scroller)
            page.changed.connect(self.changed)
        self.page_list.setFixedWidth(self.page_list.sizeHintForColumn(0) + 2 * space["space_settings_padding"])
        self.page_list.currentRowChanged.connect(self._stack.setCurrentIndex)
        self.page_list.setCurrentRow(0)
        line = QHBoxLayout(self)
        line.setContentsMargins(*[space["space_settings_padding"]] * 4)
        line.setSpacing(space["space_settings_padding"])
        line.addWidget(self.page_list)
        line.addWidget(self._stack, 1)
        widest = max(page.sizeHint().width() for page in self.pages)
        tallest = max(page.sizeHint().height() for page in self.pages)
        room = QGuiApplication.primaryScreen().availableGeometry().height() - 2 * space["space_window_margin"]
        self._stack.setMinimumWidth(widest + self._scroll_bar_width())
        self.resize(self.page_list.width() + widest + self._scroll_bar_width() + 3 * space["space_settings_padding"],
                    min(tallest + 2 * space["space_settings_padding"], room))

    def _scroll_bar_width(self) -> int:
        return theme.layout()["space_settings_row"]  # the style sheet's scroll bar

    def reflect(self, section: str, key: str, value) -> None:
        for page in self.pages:
            page.reflect(section, key, value)
        self._show_resets()

    # --- back to the defaults (issue #9) --------------------------------------------------

    def _resettable(self) -> list[Page]:
        return [page for page in self.pages if page is not self.presets]

    def _show_resets(self) -> None:
        """Each button is gray while there is nothing for it to put back."""
        changed = reset.changes(self._settings)
        for page in self._resettable():
            page.restore_button.setEnabled(not changed.keys().isdisjoint(page.resets))
        self.reset_all_button.setEnabled(bool(changed or self._settings.get(reset.PLACES)))

    def _change(self, page: Page, name: reset.Name, default) -> tuple[str, str]:
        now = page.words(name, self._settings[name[0]].get(name[1]))
        return page.resets[name][0], f"{now}  →  {page.words(name, default)}"

    def _stops_saving(self, changed: dict) -> list[str]:
        saving = next(page for page in self.pages if isinstance(page, SavingPage)).being_saved()
        stops = any((section, "enabled") in changed for section in saving)
        return [t("This session's saving stops now; its files are kept.")] if stops else []

    def _ask_to_restore(self, page: Page) -> None:
        changed = reset.changes(self._settings, page.resets)
        self._ask(t("Restore the defaults on the {page} page?", page=page.title),
                  [self._change(page, name, changed[name]) for name in page.resets if name in changed],
                  [*self._stops_saving(changed), t("The other pages stay as they are.")], list(page.resets))

    def _ask_to_reset_all(self) -> None:
        changed, rows = reset.changes(self._settings), []
        pages = [page.title for page in self.pages if not changed.keys().isdisjoint(page.resets)]
        if pages:
            rows.append((t("Pages with changes"), t(", ", context="list").join(pages)))
        into = ("languages", "translate_into")
        if into in changed:
            rows.append(self._change(self._languages, into, changed[into]))
        if self._settings.get(reset.PLACES) or not changed.keys().isdisjoint({("window", "locked"), ("window", "shown")}):
            rows.append((t("Subtitle window"), t("Back to the bottom center, shown and unlocked")))
        self._ask(t("Reset all settings?"), rows, [*self._stops_saving(changed), t(
            "These stay: your keys, your presets, this month's usage, saved files, the speech models and their folder, "
            "and Test my PC's results.")], None)

    def _ask(self, question: str, rows: list[tuple[str, str]], notes: list[str], names: list[reset.Name] | None) -> None:
        labels = {name: label for page in self.pages for name, (label, _) in page.resets.items()}
        self.question = ResetQuestion(question, rows, notes, self)
        self.question.accepted.connect(lambda: self.reset_asked.emit(names, labels))
        self.question.open()

    # --- presets (issue #10) ---------------------------------------------------------------

    def _ask_to_update(self, preset: presets.Preset) -> None:
        now = presets.values_now(self._settings)
        names = presets.changes(self._settings, preset.values)
        names = [name for name in presets.SETTINGS if name in names or name not in preset.values]
        old, new = presets.in_effect({**now, **preset.values}), presets.in_effect(now)
        rows = []
        for name in names:
            page = next(page for page in self.pages if name in page.resets)
            before = page.words(name, old[name]) if name in preset.values else t("not in the preset")
            rows.append((page.resets[name][0], f"{before}  →  {page.words(name, new[name])}"))
        self._ask_about(t("Update the preset {name}?", name=preset.name), rows, [t("Your settings stay as they are.")],
                        t("Update"), lambda: self.update_preset_asked.emit(preset.name))

    def _ask_to_delete(self, preset: presets.Preset) -> None:
        self._ask_about(t("Delete the preset {name}?", name=preset.name), [],
                        [t("This can't be undone. Your settings stay as they are.")],
                        t("Delete"), lambda: self.delete_preset_asked.emit(preset.name))

    def _ask_about(self, question: str, rows: list, notes: list[str], yes: str, asked: Callable) -> None:
        self.question = ResetQuestion(question, rows, notes, self, yes)
        self.question.accepted.connect(asked)
        self.question.open()

    def open_presets(self) -> None:
        """Save or edit presets... in the lists of presets."""
        self.page_list.setCurrentRow(self.pages.index(self.presets))
        self.open()

    def show_hotkey_problem(self, name: str, text: str) -> None:
        self._general.show_hotkey_problem(name, text)

    def set_running(self, running: bool) -> None:
        for page in self.pages:
            page.set_running(running)

    def open_languages(self) -> None:
        """All languages... on the subtitle window."""
        self.page_list.setCurrentRow(self.pages.index(self._languages))
        self.open()

    def open_translation(self) -> None:
        """Open settings, where a session translates nothing: ready for the key."""
        self.page_list.setCurrentRow(self.pages.index(self._translation))
        self.open()
        self._translation.key_edit.setFocus()

    def open(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
