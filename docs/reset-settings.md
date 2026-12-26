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
