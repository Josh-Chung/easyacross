# Presets

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`) for GitHub issue #10, started
2026-12-26.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-26, with Back to previous settings
added.**

### The need

Issue #10 (Josh): what people watch changes, and several settings change with
it. Going from a French film to Japanese songs means a new spoken language
and One sentence per line off; going back means undoing both. Each change is
quick, but there are several each time, and one is easy to forget.

Josh's choices (2026-12-26): **the user's own presets only**, no ready-made
ones; a preset holds **what is watched and how the subtitles look**; it is
picked from **the subtitle window and the tray menu**; it **stays as it was
saved** until the user updates it.

### Requirements

1. **A preset is a name and 15 settings:**

   | Group | Settings |
   |---|---|
   | Languages | What PC audio speaks, what the microphone speaks, the language to translate into, the second language |
   | Sources | PC audio on or off, microphone on or off |
   | Lines | One sentence per line |
   | Look | Theme, font, size, the two text colors, background, line pairs, source mark |

   A choice such as "Follow Windows" is kept as that choice.
2. **It never holds or changes anything else.** Above all: the translator
   (B2), saving a transcript, audio or lookups, keys, hotkeys, the microphone
   device, the folders, the interface language, More accurate or Lighter, and
   the window's place, size, lock and whether it shows.
3. **Picking one:** a **Presets** button beside the subtitle window's other
   buttons, and **Presets** in the tray menu, show the same list. A click on a
   name applies it, without a question. With no preset yet, the list offers
   only the way to save one.
4. **The check mark** is beside each preset whose 15 settings are all as they
   are now. A change to any of them takes it away; setting it back brings it
   back.
5. **Saving, updating, renaming and deleting** are on a new **Presets** page
   in Settings, which the list opens too.
   - **Save as preset** keeps the settings as they are now under a new name.
   - **Update** puts the settings of now into that preset. It asks first,
     showing what changes.
   - **Delete** asks first. It removes the preset and changes no setting.
6. **Names:** 1 to 30 characters, no two alike (large and small letters count
   as the same). A name that cannot be used says why, and nothing is saved.
   At most 20 presets, listed in the order they were saved.
7. **It works during a session,** and applies at once. Picking a preset never
   starts or stops a session.
8. **A missing speech model:** the app asks to download it, as choosing the
   language does. The rest of the preset applies at once; what needs the model
   follows when it is there, and Not now drops it.
9. **Everything stays in step:** Settings pages, the tray's check marks and
   the window's buttons show the new settings at once.
10. **All or nothing.** If the settings file cannot be written, a message says
    so, and every setting and preset stays as it was.
11. **Resets leave presets alone.** Restore defaults and Reset all settings
    never delete or change one, and the full reset's question says so.
12. **A damaged or edited presets file never stops the app.** A preset that
    cannot be read is left out; a value this version does not know is skipped,
    and the rest applies.
13. **Local and private:** presets stay on the PC. The log says that a preset
    was applied, never its name.
14. **Back to previous settings,** in the list under the presets. When a
    preset is picked while the settings of now are in no preset, the app
    remembers those 15 settings; this brings them back. Picking one preset
    after another keeps them, so looking around never loses them. It shows
    only when it would change something, and lasts until the app closes.
15. **In English, Simplified and Traditional Chinese,** as the rest of the
    app.

### Left out

- Ready-made presets.
- A hotkey for each preset, and choosing one by itself from the program that
  plays.
- Sharing presets between PCs, and changing their order.
- Going back more than one step, or after the app was closed: a preset is
  the way to keep settings.

### Who and where

Everyone who uses the app, on every PC it runs on; most of all people who
watch in more than one language.

### Success criteria

Each has a right answer known in advance, checked by a test in seconds:

- Save, change all 15 settings, pick the preset: all 15 are as saved, and
  every other setting is exactly as before.
- The check mark shows if, and only if, all 15 are the same.
- With a paid translator chosen, or none, and saving on or off, picking any
  preset changes neither.
- Change the settings, pick one preset, then another, then Back to previous
  settings: all 15 are as they were before the first pick.
- After a failed write, a refused name or Cancel, both files are unchanged.
- After a full reset, the presets are the same, byte for byte.
- With a model missing, everything else applies, and the language follows
  after the download.

### Boundaries and targets

Boundaries touched: none. No preset can switch to a paid provider (B2) or
turn saving on (B1). A preset can turn the microphone on, as its button does;
the button and the tray show it, and the sound stays on the PC. Targets
changed: none.

## Product requirements (PRD)

**Status: waiting for Josh's confirmation.**

Path A (build), on `feature/presets`: milestone M5 (settings, window, tray).
Each test is seen failing before its code.

### Features

**F1. The presets file** (new: `infra/presets_file.py`)

- `%APPDATA%\RealtimeSubtitles\presets.json`, beside the settings file and
  apart from it: a reset, or a damaged settings file, cannot touch it. JSON
  with a version number and a list of names, each with its 15 values.
- Replaced whole through a temporary file, as the settings file is.
- A file that cannot be read gives no presets, and is kept under another name
  before the next save replaces it: presets are the user's own work.

**F2. What a preset is** (new: `app/presets.py`, no Qt)

- The 15 settings in one list; the values of now, taken from the settings;
  and whether a preset matches them. For the font, size, colors and
  background, "the theme's own" and the same value chosen by hand count as
  equal, as they do for a reset.
- Names: spaces at the ends are dropped, then 1 to 30 characters, no two
  alike, at most 20 presets.
- A value is checked before it is used: a known theme, a known language, a
  number inside its control's range, true or false. One that fails is
  skipped.
- The remembered settings for Back to previous settings, in memory only.

**F3. Applying one** (`app/controller.py`)

- One way for a reset and a preset: work out what changes, write the
  settings file once, then let each setting take effect through the same path
  as a click on its control. A value equal to its default is not written, as
  the file holds only what the user changed.
- A language whose speech model is missing waits, as after a reset; so does a
  source that would start with it in a running session.
- Log: `preset_applied`, with no name and no value.

**F4. The list** (new: `ui/presets_menu.py`)

- The presets, the check mark, a line, Back to previous settings, and **Save
  or edit presets...**, which opens the Settings page. One class, shown in
  three places:
  - the **Presets** button, after the language button;
  - the tray menu, as **Presets**, under One sentence per line;
  - the language menu's first entry, **when the window is too narrow** for
    the button. Measured 2026-12-27: the row needs up to 526 pixels with the
    button and up to 434 without it; the window's usual width is 60% of the
    screen's, but 480 on a screen 800 wide.
- A name shows as it was typed: an "&" in it is no shortcut.

**F5. The Presets page in Settings** (new: `ui/settings_presets.py`)

- After Languages. **Save a new preset:** a name and **Save as preset**;
  beside it, in words, why a name is refused.
- **Your presets:** a row for each, with **Update**, **Rename** and
  **Delete**. Update is gray while the preset matches the settings of now.
  Rename turns the name into a field: Enter keeps it, Esc leaves it.
- Update and Delete ask in the window made for resets
  (`ui/reset_question.py`): Update lists each value before and after; Cancel
  is the default.
- No Restore defaults on this page: a preset has no default. The full reset's
  question adds "your presets" to what stays.

**F6. Words and docs**

| English | Simplified | Traditional |
|---|---|---|
| Presets | 预设 | 預設集 |
| Save as preset | 存为预设 | 存成預設集 |
| Back to previous settings | 恢复之前的设置 | 還原先前的設定 |
| Save or edit presets... | 保存或编辑预设... | 儲存或編輯預設集... |
| Update, Rename, Delete | 更新、重命名、删除 | 更新、重新命名、刪除 |

In Traditional Chinese 預設 alone means "default", which the app uses in
還原預設值; 預設集 keeps the two apart.

The Settings Contract gets a row, both friends' guides a short part, and the
README a line.

### Tests they start from

| Check | Starts from |
|---|---|
| Picking gives back all 15 settings and touches no other | settings with every value changed |
| The check mark is true for each of the 15, changed one at a time | a saved preset |
| Provider and saving stay, whatever a preset's file says | a file edited to hold them |
| Back to previous settings, after one pick and after two | the real controller |
| A failed write changes nothing; a damaged file is kept aside | a folder that refuses; a broken file |
| Names: empty, too long, alike but for large letters, the 21st | the name check |
| A missing model asks; the rest applies; Not now drops it | the stand-in for the model check |
| A running session gets languages, sources and lines at once | the stand-in session |
| The full reset leaves the file the same, byte for byte | a file with presets |
| No name in the log | the log after save, pick and delete |
| The button moves into the menu in a narrow window, and nothing is cut | the interface-fit test, three languages, with and without Lighter |

By hand: Josh sees pictures before the build, then tries it in the built app
with a session running.

### Impact

- **PC test:** none; recognition does not change.
- **Boundaries touched: none.** B1: presets stay on the PC, and no saving
  switch is among the 15. B2: nor is the translator. B3: devices are only
  listened to.
- **Targets changed: none.**
- **Gates:** M5's settings checks gain the table above; the M5 disk scan runs
  unchanged.

### Order

F1 and F2, then F3, with their tests; F4 and F5; F6; the full suite; the
built app.
