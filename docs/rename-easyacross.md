# EasyAcross: a new name for the tool

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Issue #7
suggested it, and [selection-translation.md](selection-translation.md) left it
for later.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-29.**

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
   name was. The Chinese guide introduces it once as **EasyAcross（易达意）**
   (Josh, 2026-12-29).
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
   and that a taskbar pin to the old app has to be made again, and the tray
   icon shown again if Windows hides it.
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

1. **The Chinese name is 易达意** (Josh, 2026-12-29): 易 is easy, and 达意 is
   to get one's meaning across. The app, the installer and the Start menu show
   EasyAcross in Chinese too, so there is one name to look for. 易客 was
   dropped: customer-management apps use it.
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

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-29.**

Path A (build), on `feature/rename-easyacross`: milestones M5 (the names
shown, the save folder) and M6 (build, installer, update). Each test is seen
failing before its code.

### Features

**F1. The name on screen** (`ui/tray.py`, `packaging/notices.py`)

- `APP_NAME` becomes `EasyAcross`; every window title, the tray's tooltip and
  its notices already take it from there.
- The third-party notices file starts with the new name.

**F2. The save folder** (`config/defaults.toml`, `infra/settings.py`)

- The default becomes `{Documents}\EasyAcross`.
- The settings file's version goes from 2 to 3. One from an earlier version,
  with no save folder chosen, is read as if `{Documents}\Realtime Subtitles`
  had been picked, and the next save writes that down. This is how the
  languages were kept in version 2.
- Those users see the folder's path in Settings instead of "Default folder".
  **Default folder**, or a reset, then gives `Documents\EasyAcross`: a
  choice they make themselves.
- Someone who never changed a setting has no settings file and gets the new
  folder. Saving is off by default, so the tool had saved nothing for them.

**F3. The programs** (`packaging/realtime_subtitles.spec`,
`packaging/make_installer.py`, `ui/test_my_pc_window.py`)

- `EasyAcross.exe`, `EasyAcross-cli.exe`, in `build/dist/EasyAcross`.
- The spec, the installer script and the Python package keep their file names:
  only developers see them.

**F4. The installer** (`packaging/realtime_subtitles.iss`)

- New: the app's name, the Start menu entry, the name in the list of
  installed apps, the web address, `EasyAcross-Setup-<version>.exe`, and
  `Programs\EasyAcross` as a new install's folder.
- **Unchanged: `AppId`,** by which it finds and replaces the old version. An
  update stays in the folder the old one is in, so for today's users that
  folder keeps its old name.
- **An update deletes three things by their exact names:** the two old program
  files and the old Start menu entry. Nothing is deleted by a pattern.
- **The old uninstall step must not run beside the new one.** Both call the
  app to remove its models, and the old one names a program that is gone. They
  share one `RunOnceId`, which is there so that a step runs only once; the
  Sandbox checks it with a models folder the user chose.

**F5. The hidden addresses stay** (`infra/paths.py`, `translation/keys.py`)

- No change to the code, except one line in each saying why the name is old.
- A test holds the four addresses at what 0.2.0 used, so a later tidy-up
  cannot break an update without failing.

**F6. The repository**

- Josh approves the rename when F1-F5 pass; until then nothing on GitHub
  changes. Then: the rename, this PC's `origin`, and every link in the
  README, the guides, `llms.txt`, the installer and Test my PC's recording.
- Checked from outside after it: the old addresses of the page, the 0.2.0
  installer and the recording's three files still answer, and the files match
  their SHA-256 pins.

**F7. Docs**

- The README, both friends' guides, `docs/requirements.md` row 14, and this
  page. The guides gain a short "Was Realtime Subtitles" note: install over
  the old version, pin it again, show the tray icon again, and the folders
  that keep the old name. The Chinese guide's title and first line carry
  易达意.
- Past releases, test reports, archived decisions and older feature documents
  stay as written.
- A proposal to the instruction files' manager: the project's name and the
  first build's save folder.

### The checks each gate gains

- **M5:** no text shown in any of the three languages has the old name, apart
  from folder paths; the save folder for a file of version 1, 2 and 3, with
  and without a folder chosen, and after a reset; the four addresses.
- **M6, tests in seconds:** the spec, the installer script and
  `make_installer.py` agree on every name; the old files are deleted by exact
  name; the uninstall step's `RunOnceId` is unchanged.
- **M6, in the Sandbox** (`packaging/update_gate.py`), once from 0.1.0 and
  once from 0.2.0, with the old app still open: today's checks, and one Start
  menu entry, one installed app, no old program file, the save folder still
  `Documents\Realtime Subtitles`.
- **The release check** (`packaging/sandbox_gate.py --release`) runs as
  before on the new names.
- **The full test suite,** in its five parts.

### Impact

- **PC test:** none; recognition does not change.
- **Boundaries touched: none.** B1: the disk scan and the key scan run
  unchanged, on the same folders.
- **Targets changed: none.**

### Tests start from

- A settings file as 0.1.0 wrote it (`update_gate.py` has one), and one as
  0.2.0 writes it.
- The released 0.1.0 and 0.2.0 installers, from GitHub.
- The three wording catalogs, read whole.

### Order

1. F5's test first, so nothing after it can move an address.
2. F2, then F1, F3 and F4, each with its tests.
3. The full suite, the build, and the update in the Sandbox.
4. Josh looks at the built app, and approves the merge and F6.
5. F6, F7, the release check on the renamed repository.
6. Version 0.3.0: Josh approves the release.

## Results (2026-12-29)

Steps 1-3 of the order above, on `feature/rename-easyacross`, on Josh's PC.

| Check | Rung | Result |
|---|---|---|
| The full test suite, in its five parts | A-check | PASS: 2,258 of 2,258 |
| The new tests, seen failing before the code | A-check | 21 failed, then passed. The test of the kept addresses passed from the start, as it guards what must not change |
| Update from 0.1.0 in a clean Sandbox, the old app open | A-check | PASS: "Start menu entries: ['EasyAcross']; installed apps: ['EasyAcross']", "files left from the old version: 0", "key: kept", "save folder: {Documents}\Realtime Subtitles" |
| Update from 0.2.0, the same way | A-check | PASS, with the same lines |
| Uninstalling after the update | A-check | PASS: the models leave a folder the user chose, and the user's own file there stays |

The installers used were the released ones (their SHA-256 match GitHub's).
After a silent update the app does not start again by itself.

Steps 4-6, the same day: Josh tried the built app and found it good, then
approved the merge (`b78a22e`), the repository's rename and the release.

| Check | Rung | Result |
|---|---|---|
| The release check in a clean Sandbox, on the installer built from `b78a22e` (SHA-256 `15cf4edb...`) | A-check | PASS: "This PC keeps up with the default settings: 2 threads, both sources." |
| The old addresses after the rename: the page, the 0.2.0 release and its installer, the recording's three files | A-check | PASS: all answer, and the three files match their pins |
| The old addresses of issue pages | A-check | FAILED: about half answer "not found", and which ones changes from minute to minute; cause unknown. Nothing in the app uses them, and every link in the project names the new address |

Released as
[v0.3.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.3.0).
