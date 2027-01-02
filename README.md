# EasyAcross

**Understand any language on your PC.** Live bilingual subtitles for everything your Windows PC plays and everything
your microphone hears: each line in the language it was spoken, with its
translation beneath it. It hears English and Chinese, including both inside one
sentence, and 14 more languages, and translates into any of 154.

> **Status: version 0.7.0 is released**
> ([download](https://github.com/Josh-Chung/easyacross/releases/tag/v0.7.0),
> 2027-01-02). The specification, the default settings, the project setup,
> milestone M1 (capture, recognition and a packaged app that decodes a test
> recording), milestone M2 (the PC test chose the recognition model),
> milestone M3 (the live pipeline), milestone M4 (translation), milestone M5
> (the subtitle window, tray, settings and saved files) and milestone M6 (the
> installer, the first-run download, Test my PC and the guide for friends)
> are done (see [Roadmap](#roadmap)). The installer, the first-run download
> and Test my PC pass the release test in a clean Windows Sandbox.

> **New in 0.7.0:** choose how saved audio sounds: Speech, Films or Music, the last
> two in full stereo ([audio quality](docs/audio-quality.md)).

> **New in 0.6.2:** hold a key to talk, with the microphone off the rest of the
> time ([hold to talk](docs/hold-to-talk.md)); the microphone can turn itself off
> ([how](docs/microphone-off-by-itself.md)); clearer with a screen reader, and the
> windows follow Windows' Text size.

> **New in 0.6.1:** the window says when it is listening, and why nothing is
> translated; a cleared lookup list can be brought back; every window works from
> the keyboard, with a ring that shows where you are.

> **New in 0.6.0:** the app updates itself in one click, and can go back to an
> older version ([app updates](docs/app-updates.md)); it reminds you once a day of
> cards that are due, and can start with Windows ([review reminder](docs/review-reminder.md)).

> **New in 0.5.0:** learn what you look up ([lookup study](docs/lookup-study.md)):
> **Lookups...** shows your earlier days, with search; star a lookup, and it comes
> back for review when you are about to forget it.

> **New in 0.4.0:** hear a looked-up text and its translation
> ([read aloud](docs/read-aloud.md)), and look up text you cannot select, such
> as a picture or a Kindle page ([screen lookup](docs/screen-lookup.md)).

> **New in 0.3.0:** the name. Realtime Subtitles is now EasyAcross
> ([why, and what stays](docs/rename-easyacross.md)). An update keeps your
> settings, keys and speech models.

> **New in 0.2.0:** more languages ([PRD](docs/more-languages-prd.md)), the
> app in Chinese, looking up selected text, presets, and resetting settings.

**Installing it on your PC?** The [guide for friends](docs/friends-readme.md)
([中文版](docs/friends-readme.zh-CN.md)) covers the install (the installer is
unsigned, so Windows warns first), the first start, the microphone,
translation keys, Test my PC and saved files, one screen per task.

## What it does

- **Two sources, two streams.** PC audio (captured with WASAPI loopback --
  Windows' way of recording what the PC plays) and one microphone, as two
  independent streams that only listen.
- **Local recognition.** Speech recognition runs on your PC, free and
  live. Each spoken language has the model that tests on real speech chose for
  it, downloaded only when you choose that language.
- **Your languages.** PC audio and the microphone each have a spoken language:
  English and Chinese together, one of 15 on its own, or Detect
  automatically, which is less accurate. Every line goes into your language,
  Windows' own at first; a line already in it can go into a second language.
  Stumbles -- a word said twice, a 呃 or an "um" -- are cleaned out of
  each line (a setting, on by default).
- **Online translation.** Microsoft Translator's free tier by default. Paid AI
  translation -- Claude, or any OpenAI-compatible service (GPT, Grok, DeepSeek,
  a custom one) -- only as a switch you turn on.
- **A floating subtitle window.** Always on top: the original line with its
  translation line beneath, scrolling up. Movable, resizable, themed. Each
  line holds one sentence, and a long one is cut at a comma, so its
  translation comes sooner; switch that off for music.
- **Sessions and saved files.** A session runs from Start to Stop. A
  transcript file (plain text or SRT) and an audio file (MP3) are optional,
  off by default, and go to a save folder you pick.
- **Look up selected text.** Select text in any program and press
  Ctrl+Alt+T: a popup by the mouse pointer shows its translation, through
  the same translator, with or without a session; a list in the popup
  translates it again into another language. Speaker buttons read the text
  and its translation aloud, slowly if you like. Turn on **Save
  lookups** to keep them from day to day, search them, star those you want to
  learn, and review them just before you would forget them.
- **Look up text you cannot select.** Press Ctrl+Alt+R and drag a box around
  it: a Kindle page, code, a picture in a chat. It is read on your PC, the
  picture goes nowhere, and **Edit** corrects a misread letter.
- **In English or Chinese.** The app's own words -- menus, settings,
  notices, the installer -- follow Windows' display language: English,
  Simplified or Traditional Chinese. A setting picks one instead.
- **Easy to undo.** Restore defaults on each settings page, or reset them all;
  both show what will change and ask first.
- **One click for what you watch.** Save your languages, sources and look as a
  preset, and bring them back from the subtitle window or the tray.
- **Easy to share.** A per-user Windows installer that runs without Python.
  Each user enters their own key.

## Design commitments

Privacy and control are part of the specification, and each one becomes a
tested rule during the build:

- **Audio stays on your PC.** Recognition is local. Only finals -- the fixed
  text of each finished sentence -- go to the translator you chose. No cloud
  recognition, no telemetry.
- **A lookup sends only the text you selected,** when you press its hotkey.
  Text that looks private -- a key, a card number, an ID number, a
  password -- waits for your choice, and a part you hide never leaves the
  PC. For 30 minutes after a lookup, the Microsoft connector asks every 60
  s for its language list, without your key and without any text, to keep
  its connection open; an idle app sends nothing. Reading a lookup aloud
  uses Windows' own voices on your PC: the text goes nowhere, and the sound
  is never saved, nor heard by a running session.
- **Nothing from speech is saved unless you turn saving on,** and a lookup
  only while Save lookups is on. Logs and crash reports never hold
  subtitle or lookup text.
- **Keys stay in Windows Credential Manager** -- never in config files, logs,
  transcript files or crash reports.
- **Paid translation is opt-in.** When the free quota runs out, translation
  pauses with a notice while the original lines continue. The tool never
  switches to a paid provider by itself.
- **Devices are read-only.** Shared mode only. The tool never changes a sample
  rate, a volume or Windows' default devices.

## Requirements

- Windows 10 22H2 or Windows 11, x64
- An internet connection for translation and the first-run model download
- A Microsoft Translator free-tier key for translation
- Disk space for the speech models: 134 MB for English and Chinese, 240 to
  682 MB for each other one

## Roadmap

| Milestone | Delivers | Status |
|---|---|---|
| M1 | Packaged skeleton: capture of both sources, the engine interface, a one-folder exe | Done (2026-12-09) |
| M2 | PC test: the recognition model chosen on real hardware | Done (2026-12-10) |
| M3 | Live pipeline: two streams, sessions, device changes, echo guard | Done (2026-12-10) |
| M4 | Translation: the Microsoft provider, the Claude and OpenAI-compatible connectors, quota | Done (2026-12-10) |
| M5 | Subtitle window, tray, settings and saved files | Done (2026-12-12) |
| M6 | Release: installer, first-run model download, Test my PC | Done (2026-12-13): the third-party notices, the first-run model download, the installer (no admin rights) and Test my PC (its public test slice published as the release `test-slice-1`) pass the clean-Sandbox release test; the [guide for friends](docs/friends-readme.md) covers the unsigned installer. Released as [v0.1.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.1.0) (2026-12-13) |

After version 1, more languages ([issue #2](https://github.com/Josh-Chung/easyacross/issues/2)):
released in [v0.2.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.2.0) (2026-12-27). The name EasyAcross
([PRD](docs/rename-easyacross.md)): released in
[v0.3.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.3.0) (2026-12-29). Read aloud
([PRD](docs/read-aloud.md)) and screen lookup ([PRD](docs/screen-lookup.md)): released in
[v0.4.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.4.0) (2026-12-29). Lookup study
([PRD](docs/lookup-study.md)): released in
[v0.5.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.5.0) (2026-12-30). The review
reminder ([PRD](docs/review-reminder.md)) and app updates ([PRD](docs/app-updates.md)): released in
[v0.6.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.6.0) (2026-12-30). The usability
fixes: released in
[v0.6.1](https://github.com/Josh-Chung/easyacross/releases/tag/v0.6.1) (2026-12-31). The microphone
turning itself off ([PRD](docs/microphone-off-by-itself.md)) and hold to talk
([PRD](docs/hold-to-talk.md)): released in
[v0.6.2](https://github.com/Josh-Chung/easyacross/releases/tag/v0.6.2) (2027-01-01). Audio quality
([PRD](docs/audio-quality.md)): released in
[v0.7.0](https://github.com/Josh-Chung/easyacross/releases/tag/v0.7.0) (2027-01-02).

Left out of version 1 on purpose: karaoke word timing, auto-update (added in 0.6.0), code signing, macOS and Linux, telling
speakers apart within one source, and a GPU path.

## How this project is built

This project is built by AI coding agents working to a written specification,
with a human owner making the decisions.

- **Entry files** -- [`CLAUDE.md`](CLAUDE.md), [`AGENTS.md`](AGENTS.md) and
  [`GEMINI.md`](GEMINI.md) are byte-identical, one per agent (Claude, Codex,
  Gemini). They hold the product, its boundaries and the workflow.
- **Companion files** -- [`.workflow-references/`](.workflow-references/)
  holds the detailed rules: capture and recognition, translation, subtitle
  output, packaging, visual presentation, git, and the
  [glossary](.workflow-references/glossary.md).
- **Requirements** -- [`docs/requirements.md`](docs/requirements.md) holds
  the product statement and the confirmed Settings Contract (the default
  settings); [`config/defaults.toml`](config/defaults.toml) holds the same
  values as the app loads them.
- **Data flow** -- [`docs/data_flow_diagram.md`](docs/data_flow_diagram.md)
  shows how audio and text move between threads, what may cross the network,
  and the session, device, translation and quota state machines.
- **Licenses** -- [`docs/third-party-licenses.md`](docs/third-party-licenses.md)
  records every library, model and tool with its license, before it is added.
- **Project memory** -- [`MEMORY.md`](MEMORY.md) records facts, decisions
  with the alternatives considered, and lessons learned; what a session
  rarely needs moves to [`MEMORY-archive.md`](MEMORY-archive.md) (decisions
  about one finished area), [`MEMORY-archive-errors.md`](MEMORY-archive-errors.md)
  (errors already fixed) and [`MEMORY-archive-history.md`](MEMORY-archive-history.md)
  (the milestones' gate evidence).

## Development setup

Windows 10 22H2 or Windows 11, x64.

1. Install **Python 3.12 from python.org** and **[uv](https://github.com/astral-sh/uv)**,
   for example with winget: `winget install --id Python.Python.3.12 --exact --scope user`
   and `winget install --id astral-sh.uv --exact`.
2. Create the virtual environment, install the locked, hash-checked
   requirements, and fetch the subtitle typeface (Noto Sans SC, about 17 MB,
   checked against its pins in
   [`fonts.toml`](src/realtime_subtitles/ui/fonts.toml)) and the license
   texts no installed package carries (about 0.6 MB, pinned in
   [`licenses.toml`](packaging/licenses.toml)). The build ships both, but
   git never holds them:

   ```sh
   uv venv -p 3.12 --seed .venv
   uv pip install --python .venv --require-hashes -r requirements.txt -r requirements-dev.txt
   uv pip install --python .venv --no-deps --no-build-isolation -e .
   .venv/Scripts/python packaging/fetch_fonts.py
   .venv/Scripts/python packaging/notices.py
   ```

3. Run the tests and the start-up self-check:

   ```sh
   .venv/Scripts/python -m pytest
   .venv/Scripts/python -m realtime_subtitles.app.selfcheck
   ```

4. Turn on the privacy guard and the push guard once per clone: `git config core.hooksPath scripts/hooks`.
5. Download the default recognition model (about 134 MB) into the data
   folder's `models/`. The data folder holds models, PC-test recordings and
   test sets: `%LOCALAPPDATA%\RealtimeSubtitles` (the tool's old name, kept so
   that an update finds it) by default, or the folder in
   the environment variable `RTS_DATA_DIR` (for a larger drive). The file
   names, sizes and SHA-256 pins are in
   [`models.toml`](src/realtime_subtitles/recognition/models.toml); every
   file is checked against its pin, and a cut-off download continues where it
   stopped when run again:

   ```sh
   .venv/Scripts/python -m realtime_subtitles.app.main --download-model
   ```

   The app can keep the models alone in another folder (Settings,
   Languages); this command and the tools then use that folder too. A drive
   inside the PC loads them fastest.

   The desktop app does the same by itself: opened without its model, it
   shows the download size and fetches the model once you click Download.

6. Decode the test WAV, and capture PC audio and the microphone for 10
   seconds (play something while it runs, or PC audio counts no frames):

   ```sh
   .venv/Scripts/python -m realtime_subtitles.app.main --decode-wav tests/fixtures/zh_en_librivox.wav
   .venv/Scripts/python -m realtime_subtitles.app.main --capture-test 10
   ```

   For the PC test, `--record SECONDS` saves both sources as WAV files in
   the data folder's `pc-test/`, never inside the repository (`--record-dir`
   picks another folder).
   Start speaking when it prints "Recording now" (opening the devices takes
   a few seconds). It reports each file's peak level, flags a nearly silent
   one, and reports any microphone sound lost because the PC was too busy:
   record 5 seconds while speaking first, to check the input channel and the
   gain.

   A live session (milestone M3): `--session SECONDS` listens to both
   sources and prints each subtitle line as it closes, marked `[PC]` or
   `[Mic]`, with any notice such as "Microphone disconnected"; Ctrl+C ends
   it early. Plug or unplug a device while it runs, and it reopens within
   about 2 seconds. At the end it checks that every device's format, volume
   and mute, and Windows' default devices, are as before. `--no-text` prints
   only the notices and counts. Events go to the data folder's `logs/`,
   never with subtitle text.

   Translation (milestone M4): keep a key for each provider you use with
   `--set-key PROVIDER` (`microsoft`, `claude`, `openai`, `xai`,
   `deepseek` or `custom`). It asks for the key with hidden typing and keeps
   it in Windows Credential Manager, never in a file; Enter alone removes
   it. `--translate-test PROVIDER` translates two fixed lines and checks the
   replies. `--session` then prints each line's translation beneath it,
   with Microsoft Translator unless `--translator PROVIDER` picks another;
   `--translation-model` changes the model, Custom also needs `--base-url`,
   and a regional Microsoft resource needs `--region`. Characters and
   tokens sent are counted per provider per month in
   `%APPDATA%\RealtimeSubtitles\usage.json`.

   Selection translation (issue #7): `--read-selection
   SECONDS` waits that long while you select text in another program, then
   reads the selection through UI Automation three times, half a second
   apart, and prints what each attempt found. Nothing is copied, pressed or
   saved. `--check-clipboard-history` checks that the tool can delete its
   own copy from Windows' clipboard history (Win+V): it saves your
   clipboard, copies a marker text, deletes that one history entry, puts
   your clipboard back and compares. It changes the clipboard for a moment,
   and it does not run while the history is full (25 entries), since a new
   copy would push out the oldest unpinned entry.

   The PC test itself (milestone M2) needs the shortlist's model files (each
   with its source and pin in `models.toml`) and the public test slice: put
   ASCEND's test file in the data folder's `test-sets/ascend/`, then run

   ```sh
   .venv/Scripts/python tools/make_ascend_slice.py
   .venv/Scripts/python -m realtime_subtitles.pctest
   ```

   Results are summed up in [docs/pc-test-report.md](docs/pc-test-report.md).

   To time the live pipeline against the performance targets (partial text
   and final lines on screen, an hour with both streams, CPU and memory),
   close the app and run

   ```sh
   .venv/Scripts/python tools/measure_pipeline.py --minutes 60
   ```

   It plays the public test slice through a real session from stand-in
   devices. Translation is off unless you add `--translate`, which uses
   your kept key and counts toward the month's usage; Step 3's delay targets
   are measured with it on, and every translation attempt is kept with how
   long it took and how it ended, so failures can be traced to their kind.
   While it runs, it notes which programs use the CPU, so a stream falling
   behind can be laid against its cause.
   `--line-closing-silence
   0.8` tries another line-closing silence (the silence after speech before a
   line closes), for that run only. Results are in
   [docs/test_report.md](docs/test_report.md); runs against the targets as
   first written are in [docs/performance-report.md](docs/performance-report.md).

7. Run the desktop app (milestone M5): with no command, the subtitle window
   opens with its tray icon. If your data folder is not the default, set
   `RTS_DATA_DIR` first, as in step 5.

   ```sh
   .venv/Scripts/python -m realtime_subtitles.app.main
   ```

   Press **Start** in the window (or Ctrl+Alt+S) to begin a session and
   **Stop** to end it; the **PC** and **Mic** buttons beside them switch each
   source on or off, and are outlined instead of filled while it is off. The
   button with an arrow, such as **→ English**, chooses each source's spoken
   language and the language lines go into. With the Outline
   only theme, while a session runs, the buttons show while the mouse is over
   the window. Ctrl+Alt+H (or **Show subtitle window** in the tray menu)
   shows or hides the window, as **Hide** at its top right does; opening the
   app, also while it runs, and starting a session show it. Ctrl+Alt+M turns the
   microphone on or off, even while the window is locked. While a source is
   off, the window says "PC audio off" or "Mic off" at its top right.
   **Settings...**, Sources, **Turn off by itself** lets go of a forgotten
   microphone after 5, 10 or 30 minutes without words, for that session only
   ([URD and PRD](docs/microphone-off-by-itself.md)); it is off at first.
   **Hold to talk**, there or in the tray menu, lets a microphone that is off
   hear you while you hold Right Ctrl, or another key you choose
   ([URD and PRD](docs/hold-to-talk.md)); also off at first.
   Select text in any program and press Ctrl+Alt+T to see its translation
   in a popup by the mouse pointer, with or without a session (issue #7:
   the [URD](docs/selection-translation.md) and the
   [PRD](docs/selection-translation-prd.md)).
   Text that looks private -- a key, a card number, an ID number, a
   password -- is held back until you choose to hide it, send it or cancel.
   Where a program cannot share its selection (WeChat, Telegram), the popup
   offers to read it by copying, this once or always: the text is on the
   clipboard for a moment, then your clipboard is put back and the copy
   removed from clipboard history. Never in a terminal, VS Code, Kindle
   (which copies only with its own Copy button) or a program run as
   administrator.
   Windows usually keeps no copy in clipboard history; if a copy does
   push the oldest unpinned entry out of a full history (25 entries), the
   popup says so. Settings, General changes both. **Lookups...** in the
   tray menu lists this run's lookups, newest first, each with **Copy**, and
   a search box; they are kept in memory only, and **Clear** forgets them, with
   **Undo** until the window closes.
   **Save lookups** (tray menu, or Settings, Saving; off by default) also adds
   each one to `lookups_YYYY-MM-DD.txt` in the save folder: its time, the text
   and its translation, with a private part you hid saved as `[hidden]`. The
   window then shows earlier days too, and a star beside a lookup makes it a
   card to learn: **Review** asks the cards due, which come back after 1, 3,
   7, 14 and 30 days ([lookup study](docs/lookup-study.md)). Once a day a Windows
   notice says how many are due, at an hour set in Settings, General; there the
   app can also be started with Windows, in the tray only
   ([review reminder](docs/review-reminder.md)).
   The speaker button beside a text, in the popup and in **Lookups...**,
   reads it aloud with a Windows voice; **Slow** reads more slowly
   ([read aloud](docs/read-aloud.md)). A gray button means Windows has no
   voice for that language: add one in Windows Settings, Time & language,
   Speech. English can have a more natural voice, which runs on this PC: the
   first English reading offers its 360 MB download, and Settings, General turns
   it on or off ([natural voice](docs/natural-voice.md)).
   For text you cannot select, press Ctrl+Alt+R (or **Look up from the
   screen** in the tray menu): the screen freezes, and you drag a box around
   the text; Esc cancels. The text is read from that picture on this PC and
   then translated like any lookup; the picture stays in memory and is let
   go at once. **Edit** corrects what was misread. The first use offers a
   23 MB download, once ([screen lookup](docs/screen-lookup.md)).
   Right-click the
   tray icon for the rest: the two sources, **One sentence per line**, **Show subtitle window**, **Lock window** (click-through),
   saving a transcript, MP3 or lookups, **Look up from the screen**, **Lookups...**, **Settings...**, **Test my PC** and **Quit**.

   **Settings...**, Saving, **Audio quality** chooses how the saved MP3 sounds: Speech
   (mono, 32 kbps), Films (stereo, 128 kbps) or Music (stereo, 192 kbps)
   ([URD and PRD](docs/audio-quality.md)).

   **Test my PC** checks whether this PC keeps up with live subtitles, and
   says what to change. It runs the speech model on a public test slice
   (12 MB, downloaded the first time and checked against its SHA-256 pins),
   on both sources at once as a session would, for 10 minutes; if that is
   too slow it tries 1 thread, then one source, up to 30 minutes in all. It
   tests English and Chinese, or the languages you chose (`--my-languages` in
   a console), where a PC short of memory gets one more run. A
   different thread count is then one click away. It will not start while
   a session runs. The same test runs in a console:

   ```sh
   .venv/Scripts/python -m realtime_subtitles.app.main --test-my-pc
   ```

   Its result -- numbers only -- is saved in the data folder's `pc-test`
   folder.

8. Build the one-folder app, then run it in a clean Windows Sandbox (turn on
   the Windows Sandbox feature first; it needs Windows Pro or Enterprise):

   ```sh
   .venv/Scripts/pyinstaller --noconfirm --distpath build/dist --workpath build/work packaging/realtime_subtitles.spec
   .venv/Scripts/python packaging/sandbox_gate.py
   ```

   The folder `build/dist/EasyAcross` holds two programs:
   `EasyAcross.exe` opens the app with no console window, and
   `EasyAcross-cli.exe` runs the command-line checks above
   (`--decode-wav` and the rest) in a console; the Sandbox gate runs that one.
   Beside them, `THIRD-PARTY-NOTICES.txt` lists every bundled component and
   downloadable model with its license texts; the build stops if any is
   missing.

9. Build the per-user installer from that folder (needs
   [Inno Setup 7](https://jrsoftware.org/isdl.php)):

   ```sh
   .venv/Scripts/python packaging/make_installer.py
   ```

   It writes `build/installer/EasyAcross-Setup-<version>.exe`, which
   installs into the user's own Programs folder with no admin rights and adds
   a Start menu entry. Its uninstaller removes the program, the downloaded
   models (in a folder the user chose, only the app's own files) and Test my
   PC's test slice, and keeps the save folder, the settings and Test my PC's
   results.

   Then test the installer in a clean Windows Sandbox:

   ```sh
   .venv/Scripts/python packaging/sandbox_gate.py --release
   ```

   It installs silently, downloads the speech model (134 MB; the Sandbox gets
   the network for this run only) and checks every file, decodes the test
   recording with the installed app, runs Test my PC with its shortest runs
   (one pass of the test slice, about 6 minutes each, to keep the gate short)
   and quotes its report, checks that the notices sit beside the programs,
   uninstalls, and checks that the program, the models and the test slice are
   gone while Test my PC's results, a file in the save folder and one in the
   settings folder are still there. The Sandbox's own account is an
   administrator, so the gate starts the installer with those rights removed
   (`runas /trustlevel:0x20000`, Windows' Basic User level), checks from
   inside that it has none, and shows where the installer registered itself:
   under the current user only.

   Before a release, also test the update from an earlier version, with its
   installer in a folder of its own:

   ```sh
   .venv/Scripts/python packaging/update_gate.py <folder with the earlier installer>
   ```

   It installs the earlier version in a clean Sandbox, gives it settings, a
   made-up key and a stand-in for a speech model, then runs the new installer
   while the old app is still open. It passes when the settings and the key
   are kept, no file of the old program is left, the new app starts, and there
   is one Start menu entry and one installed app.

   From 0.6.0 on the app updates itself, so test that too, with the installer of
   the version before and the new one:

   ```sh
   .venv/Scripts/python packaging/self_update_gate.py <older installer> <newer installer>
   ```

   It updates, goes back, and makes updates fail in a clean Sandbox: a file that
   cannot be written, an app that never closes, an installer killed halfway. After
   each, the app must be open and whole ([app updates](docs/app-updates.md)).

10. Sign the installer. The app installs only what this project's key signed. The key
    is in the maintainer's YubiKey, which asks for its PIN and a touch, so only the
    maintainer can do this step, in a terminal of their own:

    ```sh
    uv venv .venv-release --python 3.12
    uv pip install --python .venv-release/Scripts/python.exe --require-hashes -r requirements-release.txt
    .venv-release/Scripts/python packaging/sign_release.py
    ```

    It writes `EasyAcross-Setup-<version>.exe.sig` beside the installer. A release
    needs both files and the tag `v<version>`. Its notes need the heading
    **What's new**, and under **中文说明** the heading **新变化**: the app shows both.
    Keep it a draft until both files are
    uploaded: without the signature, the app does not list the version.

To add a package: record its license in `docs/third-party-licenses.md`
first, add it to `requirements.in` (or `requirements-dev.in`), and recompile
with the command at the top of that file.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Third-party libraries and models keep their own licenses;
each build lists them in `THIRD-PARTY-NOTICES.txt`, beside the app's
programs, made by [`packaging/notices.py`](packaging/notices.py) from
[the license record](docs/third-party-licenses.md).
