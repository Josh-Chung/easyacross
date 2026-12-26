# Presets

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`) for GitHub issue #10, started
2026-12-26.

## User requirements (URD)

**Status: waiting for Josh's confirmation.**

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
14. **In English, Simplified and Traditional Chinese,** as the rest of the
    app.

### Left out

- Ready-made presets.
- A hotkey for each preset, and choosing one by itself from the program that
  plays.
- Sharing presets between PCs, and changing their order.
- **Undo after picking one.** Settings not saved in any preset are replaced,
  the look too. Saving them as a preset first is the way back.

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
- After a failed write, a refused name or Cancel, both files are unchanged.
- After a full reset, the presets are the same, byte for byte.
- With a model missing, everything else applies, and the language follows
  after the download.

### Boundaries and targets

Boundaries touched: none. No preset can switch to a paid provider (B2) or
turn saving on (B1). A preset can turn the microphone on, as its button does;
the button and the tray show it, and the sound stays on the PC. Targets
changed: none.
