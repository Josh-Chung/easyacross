# Reset settings to their defaults

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`) for GitHub issue #9, started
2026-12-26.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-26.**

### The need

Issue #9 (Josh): a user can change many settings "and end up with the app set
up in a way they did not mean, with no quick way back". Today only the
window's place, the save folder and a custom price have their own way back.

What the code has today (`infra/settings.py`):

- **The settings file holds only what the user changed,** on top of
  `config/defaults.toml`. A reset removes those changes.
- **A file without a version number means an app from before the languages
  could be chosen,** and gives Simplified Chinese and English. So a reset
  keeps the version number; an emptied file would not give the defaults.
- **The speech models' folder is a setting too,** but going back to the
  default folder could mean downloading the models again.

Josh's choices (2026-12-26): **a button on each page and one full reset**;
**ask first**, showing what will change; **the full reset also puts back the
window's place, size and lock**, and the page button does not. Presets are
their own task, [issue #10](https://github.com/Josh-Chung/realtime-subtitle-tool/issues/10).

### Requirements

1. **Restore defaults, on each of the six Settings pages** (General,
   Subtitles, Sources, Languages, Saving, Translation). It puts back every
   setting that can be changed on that page, except those in requirement 6,
   and nothing from another page.
2. **Reset all settings..., on the General page.** It puts back every
   setting, on any page or none, and the subtitle window: its place, its
   size, unlocked, and shown.
3. **Both ask first,** with **Restore** and **Cancel**. Cancel is the default
   button, and Esc cancels. Nothing changes before Restore is clicked.
4. **The question says what will change.** For a page: each changed setting,
   with its value now and its default. For the full reset: the pages with
   changes, whether the window moves, the language lines will go into, and
   what stays.
5. **With nothing to put back, the button is gray.** Changing a setting makes
   it available at once.
6. **Never touched:** keys in Windows Credential Manager, the month's usage
   count, saved files, the speech models and the folder they are kept in, and
   Test my PC's results.
7. **Defaults are those of a new user.** The languages follow Windows again:
   on an English Windows, lines then go into English.
8. **It works during a session.** Each setting applies when it does today:
   some at once, others from the next session. A message names what waits for
   the next session. Where the interface language changes, **Restart now**
   shows, as today.
9. **Everything stays in step:** the open Settings pages, the tray's check
   marks, the window's buttons and the hotkeys show the defaults at once.
10. **All or nothing.** If the settings file cannot be written, a message says
    so and every setting stays as it was.
11. **In English, Simplified and Traditional Chinese,** as the rest of the
    app.

### Left out

- Undo after a reset: the question shows the changes first.
- A reset in the tray menu: Settings opens from the tray even while the
  window is hidden or locked.
- A default button beside every control, and presets (issue #10).

### Who and where

Everyone who uses the app, on every PC it runs on. It matters most for
friends who tried many settings and cannot say which one went wrong.

### Success criteria

Each has a right answer known in advance, checked by a test in seconds:

- After a full reset, the settings the app loads equal a new user's, apart
  from the models' folder.
- After a page's reset, that page's settings equal the defaults, and every
  other setting is exactly as before.
- Keys, the usage file, saved files and the models are the same before and
  after, byte for byte.
- After Cancel, or a failed write, the settings file is unchanged.
- Every setting a page can change is covered by its button: a setting added
  later and forgotten makes a test fail.

### Boundaries and targets

Boundaries touched: none. No paid provider is ever switched on: the default
is Microsoft's free tier (B2). Saving goes off, never on (B1). Targets
changed: none.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-26.**

Path A (build), on `feature/reset-settings`: milestone M5 (settings, window,
tray). Each test is seen failing before its code.

### Features

**F1. Removing the choices** (`infra/settings.py`)

- One new function removes a set of choices from the user's file in a single
  write, through the same temporary file as today, so the file is never half
  written. The version number is always written.
- A removed choice is not written back as a value: when a later version
  changes a default, a user who reset gets the new one.

**F2. What each button covers** (each page's own list)

| Page | Its settings |
|---|---|
| Subtitles | theme, font, size, both colors, background, line pairs, source mark |
| Sources | both sources, microphone, input, one sentence per line, mute while PC audio plays, repeats and fillers, threads |
| Languages | both spoken languages, translate into, second language, two languages at once |
| Translation | provider, each provider's model, prices, base URL, region |
| Saving | transcript and its formats, audio, lookups, save folder |
| General | interface language, the four hotkeys, reading by copying, the clipboard history notice, start at launch |

- **Reset all settings...** removes every choice in the file except the
  models' folder: these, the window's place and size, locked and shown.
- A test compares the lists with `config/defaults.toml` and with what each
  page's controls really change, so a forgotten setting fails it.

**F3. The question** (new: `ui/reset_question.py`)

- A small window in the settings look. For a page: one row for each changed
  setting, with its name as the page has it, its value now, and its default,
  in the page's own words ("Off", "Follow Windows (English)").
- For the full reset: the pages with changes; "Translate into" now and after;
  whether the subtitle window moves; and one line on what stays.
- **Restore** and **Cancel**, in the middle; Cancel is filled with the accent
  color and is what Enter picks, and Esc cancels.
- While a file is being recorded and its saving goes off, a line says that
  the recording stops now.
- Many rows scroll; the buttons always show.

**F4. The buttons** (`ui/settings_parts.py`, `ui/settings_general.py`)

- **Restore defaults** is in the last group of each page, Defaults;
  **Reset all settings...** is beside it on General. They stand in the middle,
  since they belong to the whole page and not to one row (Josh, 2026-12-26).
- Gray while every value equals its default, however it came to be so.

**F5. Applying it** (new: `app/reset.py`, called by `app/controller.py`)

1. The file is written first. If that fails, a message says so, and nothing
   has changed.
2. Each changed setting then takes effect through the same path as a click on
   its control, without being saved again.
3. One message names the settings that wait for the next session, if one is
   running.

Four cases need care:

- **Hotkeys that were swapped.** All four are let go before the defaults are
  taken; one at a time, one would block another. A default that another
  program holds is reported beside its field, as at launch.
- **A language whose speech model is not on the PC.** As today (F6 of
  [more languages](more-languages-prd.md)): the download window asks, and
  that source keeps its language until the model is there. Not now leaves it
  as it was; everything else is reset.
- **The window's place.** When a window moves, the app saves its new place.
  After a full reset that would make a user's choice out of the default
  place, so a place equal to the default one is not saved.
- **A session is running.** It goes on. A source that was off starts
  listening, since both are on by default; the question lists it.

**F6. Words and docs**

- New wording in both Chinese scripts, with the key terms shown to Josh
  first: "Restore defaults" 恢复默认设置 / 還原預設值, "Reset all settings..."
  重置所有设置... / 重設所有設定....
- The Settings Contract gets a row, both friends' guides a short part, and
  the README a line.

### Tests they start from

| Check | Starts from |
|---|---|
| Full reset gives a new user's settings, apart from the models' folder | a file with every setting changed |
| A page's reset changes its settings only | the same file, once for each page |
| An old file without a version gives the true defaults after a reset | a file from before the languages |
| Lists complete | `config/defaults.toml`, and every control of every page used once |
| Cancel, Esc and a failed write leave the file as it was, byte for byte | a file; a folder that refuses |
| Swapped hotkeys all come back | two hotkeys holding each other's default |
| A missing model asks, and Not now keeps that language | the stand-in for the model check |
| The reset window's place is not saved | the real window |
| Keys and the usage file are not opened | stand-ins that fail when touched |
| Gray, and available again after one change | each page |
| The question fits in all three languages | the interface-fit test |

By hand: Josh sees a picture of the question and the buttons before they are
built, then tries both resets in the built app.

### Impact

- **PC test:** none; recognition does not change.
- **Boundaries touched: none.** B1: saving only ever goes off, and logs say
  that a reset happened, never a value. B2: the provider only ever becomes
  Microsoft's free tier. B3: devices are only listened to.
- **Targets changed: none.**
- **Gates:** M5's settings checks gain the table above; the M4 key scan and
  the M5 disk scan run unchanged.

### Order

F1, F2 and F5 with their tests; the pictures for Josh; F3 and F4; F6; the
full suite; the built app.
