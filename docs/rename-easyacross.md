# EasyAcross: a new name for the tool

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Issue #7
suggested it, and [selection-translation.md](selection-translation.md) left it
for later.

## User requirements (URD)

**Status: waiting for Josh's review.**

### The need

Issue #7 (Josh): "Maybe we should change the name of the tool. The mission of
this tool would be make communicating through unfamiliar languages easier."
"Realtime Subtitles" names one feature. The tool also translates selected
text, and reading aloud and OCR come next.

**The name is EasyAcross** (Josh, 2026-12-29). To get something across is to
make people understand it; it is also across languages. The tagline:
**"EasyAcross: understand any language on your PC"**.

What a search found on 2026-12-29: no GitHub project, no App Store app and no
product with this name. `easyacross.com` has been registered since 2011 and
shows a hosting company's default page. Official trademark records were not
searched; that comes first if the tool is ever sold.

### What the code has today

- **The name is in one place for the app's windows** (`ui/tray.py`), and in
  the installer script, the build and the guides.
- **The same name is also an address:** the settings folder, the data folder
  with the speech models, the entries that hold the keys, and the ID by which
  Windows knows the installed app. If one of these changed without a move, the
  app would start as if new: no settings, no keys, models to download again.
- **The default save folder has the name in it,** `Documents\Realtime
  Subtitles`. It is a default, so changing it would move the saving of
  everyone who never picked a folder.
- **Versions 0.1.0 and 0.2.0 download Test my PC's recording from the GitHub
  repository's address,** and will go on doing so.

### Requirements

1. **Everything a user sees says EasyAcross:** window titles, the tray, its
   notices, the Start menu, Windows' list of installed apps, the installer,
   the program files (`EasyAcross.exe`, `EasyAcross-cli.exe`), the notices
   file, the README and both friends' guides.
2. **It is written the same in all three interface languages,** as the old
   name was.
3. **Installing it over 0.1.0 or 0.2.0 is an ordinary update.** Settings,
   presets, keys, the month's usage count, speech models, saved files and
   Test my PC's results are all still there and in use. Nothing is downloaded
   again.
4. **One app afterwards, not two:** one entry in the Start menu and in the
   list of installed apps, and no old program file left in its folder.
5. **The hidden addresses keep the old name:** the settings and data folders,
   the key entries, the installer's ID, `RTS_DATA_DIR` and the Python package.
   The guides say so where they name such a folder.
6. **Saved files stay where they were going.** Whoever already uses the app
   keeps `Documents\Realtime Subtitles` unless they pick another folder. A new
   user gets `Documents\EasyAcross`. No saved file is moved.
7. **The GitHub repository becomes `Josh-Chung/easyacross`.** The old links go
   on working through GitHub's redirect, for the older versions too. No new
   repository may ever take the old name, because that ends the redirect.
8. **The guides tell friends once** that Realtime Subtitles is now EasyAcross,
   and that a taskbar pin to the old app has to be made again.
9. **History keeps the old name:** past releases, test reports and archived
   decisions are not rewritten.

### Who and where

Josh and the friends who have 0.1.0 or 0.2.0, on their own PCs, and everyone
who installs it from now on.

### Success criteria

Each has a right answer known in advance. The first four are checked by tests
in seconds, the last two in a clean Windows Sandbox and on GitHub:

- No text the app shows, in any of the three languages, has the old name,
  apart from the path of a folder that keeps it.
- The settings folder, the data folder, the key entries and the installer's ID
  are exactly what 0.2.0 used.
- A settings file from 0.2.0 with no save folder chosen gives `Documents\Realtime
  Subtitles`; with one chosen, that one; a new user, `Documents\EasyAcross`.
- Installer, build and program files agree on the new name.
- After 0.2.0 is updated in the Sandbox: settings, key and models are kept,
  and there is one Start menu entry, one installed app and no old program file.
- After the repository is renamed: the old addresses of the page, the release
  and Test my PC's recording still answer.

### Open points (Claude's defaults; change any at review)

1. **No Chinese name.** The app shows EasyAcross in Chinese too. One can be
   added later.
2. **The icon stays.** A new one would be its own small task.
3. **It is released as 0.3.0,** with the two fixes made since 0.2.0. Read
   aloud and OCR lookup follow in later versions.
4. **The project's folder on Josh's PC keeps its name.** Renaming it would
   break the Python environment and the agents' own notes.

### Left out

- Moving the hidden folders and keys to the new name: a risk to settings and
  keys, for a name almost nobody sees.
- Buying a web address, and a website.

### Boundaries and targets

Boundaries touched: none. Targets changed: none. No recognition or
translation changes, so no PC test.

The instruction files name the project "Realtime Subtitle Tool" and give the
old save folder as a first build's default. Agents may not edit them, so a
short proposal will go to their manager after the PRD is confirmed.
