"""The lookup popup (#7, F4): the selected text, its translation, and each step's question, by the pointer.

A frameless window on top, in the settings windows' look: their roles, text
styles and measure (V1, H1-H5). The translation ranks first, in the body
style; the selected text sits above it in the help style. Both are whole: one
longer than its lines scrolls (Josh, 2026-12-29); a message says each dead
end in words. A private part is marked bold and underlined, never by color
alone, and named in the message (H5).

It takes the keyboard once told, so Esc reaches it: Esc and Cancel close it
and give the keyboard back to the program the lookup came from; a click
elsewhere closes it too. Until then a click on it does not take the keyboard
either, so the program keeps it, and with it its selection.

Where a program cannot share its selection, it offers to read it by copying,
this once or always, saying what copying does as Windows' settings make it
true. The offer is answered by a click and never holds the keyboard: in
WeChat a copy after a yes that took it copied nothing, while Yes, which
never moves it, worked (Josh, 2026-12-19). The popup stays open while the
program copies. What a copy left behind
is a warning, told at a glance from the selected text and the translation
(G2; Josh, 2026-12-19) without a fourth hue (C3): the settings' warnings' own
bold lead, in a box of the controls' surface, a section's gap below the rest
(H2). Beside Copy, a list shows the language the text went into; another
choice translates it again (issue #2, PRD F8). A lookup from the screen may hold a misread
letter: Edit turns its text into a field, and Translate looks the corrected text up
(docs/screen-lookup.md F6); meanwhile a click elsewhere does not close the popup. It opens beside the box
drawn on the screen, not over it, where there is room. A speaker button beside each text reads it aloud
(docs/read-aloud.md). A star beside Copy makes the lookup a card to learn; while Save lookups is off it first asks,
in the popup itself, since a question in front would close it (docs/lookup-study.md F3). A pushed-out history entry is told with Don't tell me again.
"""

from ctypes import wintypes
from dataclasses import replace
from datetime import datetime
from html import escape
from typing import Callable

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QFontMetrics, QGuiApplication
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from realtime_subtitles.app.lookups import (ALREADY_YOURS, ASK_COPY, CANCEL, COPY_ALWAYS, COPY_NO, COPY_YES, COPYING,
                                            HIDE, LIMIT, NO_TEXT, NO_TRANSLATOR, NOT_TRANSLATED, NOTHING_SELECTED, PAUSED,
                                            PRIVATE, READING, SCREEN_FAILED, SEND, TOO_LONG, TRANSLATE_ANYWAY, TRANSLATED, TRANSLATING, UNREADABLE,
                                            CopyNotes, LookupState)
from realtime_subtitles.app.read_aloud import POPUP
from realtime_subtitles.infra.wording import t
from realtime_subtitles.lookup.clipboard_history import FAILED, REFUSED
from realtime_subtitles.lookup.history import Lookup
from realtime_subtitles.lookup.privacy import CARD, ID, KEY, PASSWORD
from realtime_subtitles.translation.languages import languages, same_language
from realtime_subtitles.ui import foreground, theme, tokens
from realtime_subtitles.ui.language_menu import language_name
from realtime_subtitles.ui.long_text import LongText
from realtime_subtitles.ui.natural_voice_offer import VoiceOffer
from realtime_subtitles.ui.read_aloud_buttons import SELECTED, TRANSLATION, ReadButton, SlowSwitch, with_button
from realtime_subtitles.ui.settings_parts import HAIRLINE, HelpText, SearchChoice, WarningText, measure, settings_font, style_sheet
from realtime_subtitles.ui.star_button import StarButton, why_saving
from realtime_subtitles.ui.tray import APP_NAME
from realtime_subtitles.ui.typeface import font_for

# A click on a window that is not in front asks it whether to take the keyboard (WinUser.h, Windows SDK 10.0.26100.0)
WM_MOUSEACTIVATE, MA_NOACTIVATE = 0x0021, 3


def on_windows() -> bool:
    """Whether the popup is a Windows window: tests run offscreen, where its id is not one."""
    return QGuiApplication.platformName() == "windows"

SELECTED_LINES, TRANSLATION_LINES = 6, 10  # a longer text scrolls, so the popup stays small enough to sit beside a box
MOST_SHOWN = 20_000  # characters of a selection: a whole book would take seconds to lay out; the history has it all
EDIT, CORRECT, BACK = "edit", "correct", "back"  # a screen lookup's own buttons
SAVE_AND_STAR, NO_STAR = "save and star", "no star"  # the answers where a star needs saving
SCREEN = "screen"  # draw a box instead, where a selection could not be had
WAITING = "..."
CUT = "…"


def kind_name(kind: str) -> str:
    """A private part's kind in words, for the privacy question."""
    return {KEY: t("a key"), CARD: t("a card number"), ID: t("an ID number"), PASSWORD: t("a password")}[kind]


def popup_place(pointer: tuple[int, int], size: tuple[int, int], area: tuple[int, int, int, int],
                gap: int, clear: tuple[int, int, int, int] | None = None, grows_to: int = 0) -> tuple[int, int]:
    """The top left corner: below and right of the pointer, or above or left where there is no room; never
    outside area (x, y, width, height). With clear, the box drawn on the screen: beside it -- below, above, right or
    left, the first with room -- or, where no side has room, where it covers the least of it. The side is one with
    room for a popup grows_to high, so it stays on that side as its text and translation come in."""
    (px, py), (width, height), (left, top, area_width, area_height) = pointer, size, area
    right, bottom = left + area_width, top + area_height
    tallest = max(height, min(grows_to, area_height))

    def inside(x: int, y: int, high: int) -> tuple[int, int]:
        return max(left, min(x, right - width)), max(top, min(y, bottom - high))

    if clear is None:
        x = px + gap if px + gap + width <= right else px - gap - width
        below = py + gap + tallest <= bottom or py - gap - tallest < top and py + gap + height <= bottom
        return inside(x, py + gap if below else py - gap - height, height)

    box_x, box_y, box_width, box_height = clear

    def covered(place: tuple[int, int]) -> int:
        across = min(place[0] + width, box_x + box_width) - max(place[0], box_x)
        down = min(place[1] + tallest, box_y + box_height) - max(place[1], box_y)
        return max(0, across) * max(0, down)

    below, above = (box_x, box_y + box_height + gap), (box_x, box_y - gap - tallest)
    beside = inside(box_x + box_width + gap, box_y, tallest), inside(box_x - gap - width, box_y, tallest)
    best = min((inside(*below, tallest), inside(*above, tallest), *beside), key=covered)
    if best in beside:
        return best  # its top stays where it is, however high it grows
    return inside(*below, height) if best == inside(*below, tallest) else inside(box_x, box_y - gap - height, height)


class LookupPopup(QFrame):
    """The popup by the mouse pointer: a lookup's text, its translation, and the choices its state offers."""

    chosen = Signal(int, str)  # (the lookup's number, the user's choice)
    language_chosen = Signal(int, str)  # (the lookup's number, another language to translate it into)
    corrected = Signal(int, str)  # (the screen lookup's number, its text as the user corrected it)
    screen_asked = Signal()  # Read it from the screen: draw a box around the text (docs/screen-lookup.md)
    switch_asked = Signal()  # paused: the user asked for the switch window (B2)
    quiet_asked = Signal()  # Don't tell me again: a pushed-out history entry is no longer told

    def __init__(self, copy: Callable[[str], None] | None = None, give_back: Callable[[], None] | None = None,
                 aloud=None, screen_hotkey: Callable[[], str] = lambda: "", study=None):
        """aloud: the app's ReadAloud; without one, no speaker button shows. screen_hotkey: the hotkey that reads
        text from the screen, told where a selection could not be had. study: the app's LookupStudy; without one, no
        star shows."""
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("lookupPopup")
        self.setWindowTitle(t("Selection translation - {app}", app=APP_NAME))
        colors, space = theme.settings_colors(), theme.layout()
        self.setStyleSheet(style_sheet() + f" #lookupPopup {{ border: {HAIRLINE}px solid {colors['surface_control']}; }}")
        self._copy = copy or (lambda text: QGuiApplication.clipboard().setText(text))
        self._give_back = give_back or (lambda: None)
        self._aloud = aloud
        self._screen_hotkey = screen_hotkey
        self._study = study
        self.star = StarButton(study)
        self.star.needs_saving.connect(self._ask_saving)
        self.asking_saving = False
        self._number, self._translated, self._pointer, self._was_active = 0, "", None, False
        self._clear: QRect | None = None  # the box drawn on the screen, to stay beside
        self._holds_keyboard = False  # given it by take_keyboard: until then a click on the popup does not take it
        self._state: LookupState | None = None
        self.editing = False
        column = QVBoxLayout(self)
        column.setContentsMargins(*[space["space_settings_padding"]] * 4)
        column.setSpacing(space["space_settings_row"])
        self.selected = LongText(settings_font("help"), SELECTED_LINES, colors["text_help"])
        self.selected.label.setTextFormat(Qt.TextFormat.RichText)
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName(t("The text, to correct"))
        self.editor.setFixedWidth(measure())
        self.editor.setTabChangesFocus(True)
        self.editor.textChanged.connect(lambda: self._buttons[CORRECT].setEnabled(bool(self.editor.toPlainText().strip())))
        self.editor.hide()
        self.translation = LongText(settings_font("body"), TRANSLATION_LINES)
        self.translation.label.setTextFormat(Qt.TextFormat.PlainText)
        self.translation.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message = HelpText()
        self.notes = WarningText()  # what a copy left behind
        self._notes_box = self._warning_box(self.notes, colors, space)
        self.read_selected, self.read_translation = ReadButton(aloud, SELECTED), ReadButton(aloud, TRANSLATION)
        for label, button in ((self.selected, self.read_selected), (self.translation, self.read_translation)):
            column.addLayout(with_button(label, button))
        column.insertWidget(1, self.editor)
        self.voice_offer = VoiceOffer(aloud, POPUP)
        self.voice_offer.resized.connect(self._fit)
        for widget in (self.message, self._notes_box, self.voice_offer):
            column.addWidget(widget)
        column.addSpacing(space["space_settings_section"] - space["space_settings_row"])  # H2: the actions apart
        row = QHBoxLayout()
        row.setSpacing(space["space_settings_row"])
        self._buttons = {}
        for name, label in ((CORRECT, t("Translate")), (BACK, t("Back")), ("copy", t("Copy")), (EDIT, t("Edit")),
                            (HIDE, t("Hide them and send the rest")), (SEND, t("Send anyway")),
                            (TRANSLATE_ANYWAY, t("Translate anyway")), (COPY_YES, t("Read it by copying")),
                            (SCREEN, t("Read it from the screen")), (COPY_ALWAYS, t("Always read it by copying")), (COPY_NO, t("Don't copy")),
                            (CANCEL, t("Cancel")),
                            (SAVE_AND_STAR, t("Turn on and star")), (NO_STAR, t("Cancel")),
                            ("switch", t("Switch translator...")), ("quiet", t("Don't tell me again"))):
            button = QPushButton(label)
            button.setFont(settings_font("body"))
            row.addWidget(button)
            self._buttons[name] = button
            if name == "copy":
                row.addWidget(self.star)
                row.addWidget(self._language_list())
        self.slow = SlowSwitch(aloud)
        row.addWidget(self.slow)
        row.addStretch(1)
        column.addLayout(row)
        self._buttons["copy"].clicked.connect(lambda: self._copy(self._translated))
        for choice in (HIDE, SEND, TRANSLATE_ANYWAY, COPY_YES, COPY_ALWAYS, COPY_NO):
            self._buttons[choice].clicked.connect(lambda checked=False, choice=choice: self.chosen.emit(self._number,
                                                                                                         choice))
        self._buttons[CANCEL].clicked.connect(self._dismiss)
        self._buttons["switch"].clicked.connect(self._switch)
        self._buttons["quiet"].clicked.connect(self._quiet)
        self._buttons[SCREEN].clicked.connect(self.screen_asked)
        self._buttons[EDIT].clicked.connect(self.edit)
        self._buttons[CORRECT].clicked.connect(self._correct)
        self._buttons[BACK].clicked.connect(self._stop_editing)
        self._buttons[SAVE_AND_STAR].clicked.connect(self._save_and_star)
        self._buttons[NO_STAR].clicked.connect(self._stop_editing)

    def _language_list(self) -> SearchChoice:
        self.language = SearchChoice()
        self.language.setFont(settings_font("body"))
        self.language.setAccessibleName(t("Translate into"))
        self.language.setFocusPolicy(Qt.FocusPolicy.ClickFocus)  # Esc and Enter stay the popup's until it is clicked
        self.language.lineEdit().setPlaceholderText(t("Choose a second language"))
        for code in languages():
            self.language.addItem(language_name(code), code)
        self.language.activated.connect(self._language_picked)
        return self.language

    def _language_picked(self, index: int) -> None:
        code, state = self.language.itemData(index), self._state
        if code and not (code == state.into or state.kind == ALREADY_YOURS and same_language(code, state.into)):
            self.language_chosen.emit(self._number, code)
        else:
            self._show_language(state)  # nothing to translate again: back to what holds

    def _show_language(self, state: LookupState) -> None:
        """The language the text went into; none yet where it is already in the user's, and there is no second one."""
        self.language.setHidden(not state.chooses)
        self.language.setCurrentIndex(-1 if state.kind == ALREADY_YOURS else self.language.findData(state.into))
        if self.language.currentIndex() < 0:
            self.language.clearEditText()

    @staticmethod
    def _warning_box(label: QLabel, colors: dict, space: dict) -> QWidget:
        """label in a box of the controls' surface, as wide as the text above it, a section's gap below it."""
        inset = space["space_popup_notice"]
        label.setFixedWidth(measure() - 2 * inset)
        box = QFrame()
        box.setObjectName("copyNotes")
        box.setStyleSheet(f"#copyNotes {{ background: {colors['surface_control']};"
                          f" border-radius: {tokens.RADII['radius_small']}px; }}"
                          " #copyNotes QLabel { background: transparent; }")
        inner = QVBoxLayout(box)
        inner.setContentsMargins(*[inset] * 4)
        inner.addWidget(label)
        gapped = QWidget()
        outer = QVBoxLayout(gapped)
        outer.setContentsMargins(0, space["space_settings_section"] - space["space_settings_row"], 0, 0)
        outer.addWidget(box)
        return gapped

    def buttons(self) -> list[QPushButton]:
        """In the order they sit."""
        return list(self._buttons.values())

    def show_state(self, state: LookupState) -> None:
        """Show one step of the newest lookup: its text, its translation or "...", its message and its buttons."""
        self._state, self._number, self._translated = state, state.number, state.translation
        self.editing = self.asking_saving = False
        self.editor.hide()
        self.selected.show_text(self._selected_html(state), font_for(state.text, settings_font("help")))
        self.selected.setHidden(not state.text)
        waiting = state.kind in (READING, COPYING, TRANSLATING)
        self.translation.show_text(WAITING if waiting else state.translation,
                                   font_for(state.translation, settings_font("body")))
        self.translation.setHidden(not (waiting or state.kind == TRANSLATED))
        main = self._message(state)
        self.message.say_lines(([main] if main else []) + self._offer(state))
        notes = self._notes(state.copy)
        self.notes.say(notes)
        self._notes_box.setHidden(not notes)
        shown = {TRANSLATED: ["copy"], PRIVATE: [HIDE, SEND, CANCEL], TOO_LONG: [TRANSLATE_ANYWAY, CANCEL],
                 PAUSED: ["switch"], ASK_COPY: [COPY_YES, SCREEN, COPY_ALWAYS, COPY_NO],
                 NOTHING_SELECTED: [SCREEN], UNREADABLE: [SCREEN]}.get(state.kind, [])
        if state.copy and state.copy.pushed_out:
            shown = shown + ["quiet"]
        if state.from_screen and state.kind in (TRANSLATED, NOT_TRANSLATED, ALREADY_YOURS):
            shown = shown + [EDIT]
        for name, button in self._buttons.items():
            button.setHidden(name not in shown)
        self._show_language(state)
        self.star.offer(Lookup(datetime.now(), state.text, state.translation, state.language, state.into, state.hidden)
                        if state.kind == TRANSLATED else None)
        self._offer_reading(state)
        self._fit()

    def edit(self) -> None:
        """The screen's text as a field, whole, to correct what was misread."""
        self.editing = True
        self.selected.hide()
        for button in (self.read_selected, self.read_translation, self.slow, self.language, self.star):
            button.hide()
        if self._aloud is not None:
            self._aloud.stop(POPUP)
        for name, button in self._buttons.items():
            button.setHidden(name not in (CORRECT, BACK))
        font = font_for(self._state.text, settings_font("body"))
        self.editor.setFont(font)
        wrapped = QFontMetrics(font).boundingRect(0, 0, measure(), 0, Qt.TextFlag.TextWordWrap, self._state.text).height()
        most = QFontMetrics(font).lineSpacing() * SELECTED_LINES
        # Room for one line more than the text has, within what the popup shows of a long one; more of it scrolls
        self.editor.setFixedHeight(min(wrapped, most) + QFontMetrics(font).lineSpacing() + 2 * theme.layout()["space_settings_row"])
        self.editor.setPlainText(self._state.text)
        self.editor.show()
        self.editor.setFocus()
        self._fit()

    def _correct(self) -> None:
        if text := self.editor.toPlainText().strip():
            self.corrected.emit(self._number, text)

    def _ask_saving(self, lookup: Lookup) -> None:
        """A star while Save lookups is off: why it needs saving, and nothing kept without the user's yes."""
        self.asking_saving, self._to_star = True, lookup
        self.message.say(why_saving())
        for widget in (self.star, self.language, self.slow, self._notes_box):
            widget.hide()
        for name, button in self._buttons.items():
            button.setHidden(name not in (SAVE_AND_STAR, NO_STAR))
        self._fit()

    def _save_and_star(self) -> None:
        self._study.turn_on_and_star(self._to_star)
        self._stop_editing()

    def _stop_editing(self) -> None:
        """Back to the lookup as it was."""
        self.show_state(self._state)
        self.setFocus()

    def _fit(self) -> None:
        self.layout().invalidate()  # or a popup that was taller a moment ago keeps its height
        self.layout().activate()
        self.adjustSize()
        if self.isVisible() and self._pointer is not None:
            self._place()

    def _offer_reading(self, state: LookupState) -> None:
        """The speaker buttons, once the lookup has its outcome; until then nothing of it is read."""
        if self._aloud is None:
            return
        if not state.language and state.kind != TRANSLATED:
            self._aloud.stop(POPUP)
        self.read_selected.offer((POPUP, state.number, SELECTED), state.text, state.language)
        self.read_translation.offer((POPUP, state.number, state.into, TRANSLATION), state.translation,
                                    state.into if state.kind == TRANSLATED else "")
        self.slow.setHidden(self.read_selected.isHidden() and self.read_translation.isHidden())

    @staticmethod
    def _selected_html(state: LookupState) -> str:
        text = state.text if len(state.text) <= MOST_SHOWN else state.text[:MOST_SHOWN] + CUT
        pieces, at = [], 0
        for part in state.private:
            if part.start >= len(text):
                break
            end = min(part.end, len(text))
            pieces += [escape(text[at:part.start]), f"<b><u>{escape(text[part.start:end])}</u></b>"]
            at = end
        pieces.append(escape(text[at:]))
        return "".join(pieces).replace("\n", "<br>")

    @staticmethod
    def _message(state: LookupState) -> str:
        if state.kind == NOTHING_SELECTED:
            return t("No selected text was found.")  # true too where a program hides its selection, as VS Code does
        if state.kind == NO_TEXT:
            return t("No text was found there. Some programs hide their window from other programs, so it looks empty.")
        if state.kind == SCREEN_FAILED:
            return t("The text could not be read: {reason}", reason=state.message)
        if state.kind == UNREADABLE:
            return t("Could not read the selected text.")
        if state.kind == PRIVATE:
            kinds = dict.fromkeys(kind_name(part.kind) for part in state.private)
            return t("This text may hold private data: {kinds}. Nothing has been sent.",
                     kinds=t(", ", context="list").join(kinds))
        if state.kind == TOO_LONG:
            count = t("This text has {count:,} characters, more than the {limit:,} sent without asking.",
                      count=len(state.text), limit=LIMIT)
            if not state.paid:
                return count
            cost = t("Estimated cost: about ${cost:.4f}.", cost=state.cost) if state.cost is not None \
                else t("Cost: no price is known for this model.")
            return f"{count} {cost}"
        if state.kind == PAUSED:
            return t("Translation is paused: the free limit is reached for this month.")
        if state.kind == NO_TRANSLATOR:
            return state.message
        if state.kind == NOT_TRANSLATED:
            return t("Could not translate it. Try again in a moment.")
        if state.kind == ALREADY_YOURS:
            return t("This text is already in {language}.", language=language_name(state.into))
        if state.kind == TRANSLATED and state.lost:
            return t("Not placed in the translation: {parts}", parts=t(", ", context="list").join(state.lost))
        return ""

    def _offer(self, state: LookupState) -> list[str]:
        """What to do next: the screen lookup, where a selection could not be had (Josh, 2026-12-29); or the copy
        offer, with what copying does as Windows' clipboard settings make it true."""
        if state.kind in (NOTHING_SELECTED, UNREADABLE) and (hotkey := self._screen_hotkey()):
            return [t("Some programs do not share their selected text. Press {hotkey} and draw a box around the text "
                      "to read it from the screen.", hotkey=hotkey)]
        if state.kind != ASK_COPY:
            return []
        lines = [t("This program does not share its selected text. Read it by copying?"),
                 t("The text will be on the clipboard for a moment, where programs that watch the clipboard can "
                   "see it. Then your clipboard is put back.")]
        if state.history_on:  # 25: Windows' limit (Microsoft's "Using the clipboard", read 2026-12-19)
            lines.append(t("The copy is then removed from clipboard history. When the history is full (25 "
                           "entries), a copy may push out its oldest unpinned entry: pin entries in Win+V to "
                           "keep them."))
            if state.cloud_sync_on:
                lines.append(t("Clipboard history syncs to your other devices, so the copy may reach them "
                               "before it is removed."))
        return lines + [t("You can change this later in Settings."),
                        t("Or read it from the screen: you draw a box around the text, and the clipboard is not used.")]

    @staticmethod
    def _notes(notes: CopyNotes | None) -> list[str]:
        """What reading by copying left behind."""
        if notes is None:
            return []
        lines = [t("Your oldest unpinned clipboard history entry was pushed out.")] if notes.pushed_out else []
        if notes.history in (REFUSED, FAILED):  # not found: Windows kept no copy (Josh's Telegram try, 2026-12-19)
            lines.append(t("The copy stayed in clipboard history; you can delete it in Win+V."))
        if not notes.put_back:
            lines.append(t("Your clipboard could not be put back."))
        return lines

    def open_at(self, pointer: QPoint, clear: QRect | None = None) -> None:
        """Shown by the pointer, or beside clear, the box drawn on the screen; inside its screen's work area, without the keyboard: the selection is still being
        read from the program that has it, and a popup holding the keyboard would be read in its place."""
        self._pointer, self._clear, self._was_active, self._holds_keyboard = pointer, clear, False, False
        self._keep_out_of_front(True)
        self.adjustSize()
        self._place()
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.show()

    def take_keyboard(self) -> None:
        """Once the selection is read: the keyboard comes to the popup, for Esc, and a click elsewhere closes it."""
        self._holds_keyboard = True
        self._keep_out_of_front(False)
        self.raise_()
        self.activateWindow()

    def _place(self) -> None:
        screen = QGuiApplication.screenAt(self._clear.center() if self._clear else self._pointer) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.move(*popup_place((self._pointer.x(), self._pointer.y()), (self.width(), self.height()),
                               (area.x(), area.y(), area.width(), area.height()), theme.layout()["space_popup_pointer"],
                               self._clear.getRect() if self._clear else None, self._tallest()))

    def _tallest(self) -> int:
        """The popup's height with a long text and a long translation: both scroll from there on."""
        space = theme.layout()
        lines = sum(QFontMetrics(settings_font(style)).lineSpacing() * count
                    for style, count in (("help", SELECTED_LINES), ("body", TRANSLATION_LINES)))
        return (lines + 2 * space["space_settings_padding"] + 2 * space["space_settings_row"]
                + space["space_settings_section"] + self._buttons["copy"].sizeHint().height())

    def keyPressEvent(self, event) -> None:
        """Esc closes the popup, as Cancel does; while editing, it goes back, and Ctrl+Enter translates."""
        if event.key() == Qt.Key.Key_Escape:
            self._stop_editing() if self.editing or self.asking_saving else self._dismiss()
        elif self.editing and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) \
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._correct()
        else:
            super().keyPressEvent(event)

    def changeEvent(self, event) -> None:
        """A click elsewhere takes the keyboard away: the popup closes."""
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isVisible():
            if self.isActiveWindow():
                self._was_active = True
            elif self._was_active and not self.editing and not self._own_list_open():
                self.close()

    @staticmethod
    def _own_list_open() -> bool:
        """The language list, or its search, open over the popup is no click elsewhere."""
        return QApplication.activePopupWidget() is not None

    def _dismiss(self) -> None:
        self.chosen.emit(self._number, CANCEL)
        self.close()
        self._give_back()

    def _keep_out_of_front(self, on: bool) -> None:
        """Until the popup is given the keyboard, a click on it leaves the program in front: refusing the keyboard
        alone (below) still took the front from WeChat, and no window had it as the copy began (Josh's try,
        watched, 2026-12-19)."""
        if on_windows():
            foreground.keep_out_of_front(int(self.winId()), on)

    def nativeEvent(self, event_type, message):
        """Until the popup is given the keyboard, a click on it does not take it."""
        if not self._holds_keyboard and bytes(event_type) == b"windows_generic_MSG":
            if wintypes.MSG.from_address(int(message)).message == WM_MOUSEACTIVATE:
                return True, MA_NOACTIVATE
        return super().nativeEvent(event_type, message)

    def hideEvent(self, event) -> None:
        """However it closes, a reading that began here stops."""
        super().hideEvent(event)
        self.voice_offer.hide()
        if self._aloud is not None:
            self._aloud.stop(POPUP)

    def withdraw(self) -> None:
        """The copy offer, left by Esc, a click elsewhere or another program in front: it closes and its lookup is
        cancelled; the keyboard stays where the user put it."""
        self.chosen.emit(self._number, CANCEL)
        self.close()

    def covers(self, point: QPoint) -> bool:
        """Whether this point of the screen is on the open popup."""
        return self.isVisible() and self.frameGeometry().contains(point)

    def _quiet(self) -> None:
        self.quiet_asked.emit()
        if self._state is not None and self._state.copy is not None:
            self.show_state(replace(self._state, copy=replace(self._state.copy, pushed_out=False)))

    def _switch(self) -> None:
        self.close()
        self.switch_asked.emit()
