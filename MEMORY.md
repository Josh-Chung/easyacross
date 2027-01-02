# MEMORY.md - Project Memory

> **Scope:** Persistent per-project memory for the agent building and
> maintaining the realtime subtitle tool. Read at session start, written per
> the Write Rules below. Ships with empty tables, except five starter
> Operational Rules. With its archives, `MEMORY-archive.md`,
> `MEMORY-archive-errors.md` and `MEMORY-archive-history.md`, the **only** workflow files agents modify on
> their own initiative -- all others are read-only.

> **Encoding:** structure in English; entries in the project's working
> language. UTF-8-safe edits only (BD-5), prefer targeted edits, inspect the
> diff after every edit. No emoji.

---

## Memory Architecture

**Strategy:** Hybrid (session-level awareness + cross-session persistence)
**Categories:** Project Memory, Decision Memory, Error Memory, Operational
Rules
**Anti-duplication:** `MEMORY.md` = facts, decisions, lessons, rules. Git
history = file-level changes. `docs/` = requirements, PRD, data flow diagram,
PC test report, test report. `config/defaults.toml` = the Settings Contract
values. `MEMORY-archive.md` = area-specific decisions; `MEMORY-archive-errors.md` =
Error rows once fixed; `MEMORY-archive-history.md` = finished milestones'
gate evidence and older Cleanup Log lines.
One home per item -- link, do not copy.

---

## Project Memory

*Fundamental facts (identity, stack, constraints, environment). Permanent;
corrected in place.*

| Key | Value | Last Updated | Updated By |
|---|---|---|---|
| Repository | Public on GitHub: https://github.com/Josh-Chung/easyacross (`realtime-subtitle-tool` until 2026-12-29; GitHub redirects the old address, so no repository may take that name; remote `origin`, default branch `main`); GitHub secret scanning and push protection on | 2026-12-09 | User + Claude |
| Commit identity | This repo commits as `Josh-Chung` with the GitHub noreply address (repo-local `user.email`); the global git email is never used here | 2026-12-09 | Claude |
| Privacy guard | `scripts/hooks/pre-commit`, turned on per clone with `git config core.hooksPath scripts/hooks`; extra private strings go in the untracked `.git/info/private-patterns`. The same setting turns on `scripts/hooks/pre-push`, which refuses to delete `main` or drop commits from it | 2026-12-28 | Claude |
| Dev PC | Windows 11 Pro (build 26300), Intel Core i7-8550U with 8 logical cores (the spec's design target), 15.9 GB RAM, about 12.9 GB free on C: after the Step 1 installs (15 GB before) | 2026-12-09 | Claude |
| Python | python.org 3.12.10 installed per-user (winget `Python.Python.3.12`) and used by `.venv`; 3.11.5 stays the default `python` (3.7 also present); the `py` launcher now defaults to 3.12 | 2026-12-09 | Claude |
| Build tools | uv 0.13.13, the project's own copy (winget `astral-sh.uv`, in `%LOCALAPPDATA%\Microsoft\WinGet\Links`); an older uv 0.5.29 inside Goose may come first on PATH, so check `uv --version`. Windows Sandbox turned on by Josh on 2026-12-09 (no `wsb` command on this build; the gate starts `WindowsSandbox.exe <file>.wsb`); ffmpeg 8.0.1 (gyan.dev full build, GPL) is on PATH, used as a tool only; Inno Setup 7.1.1 installed per-user by Josh on 2026-12-12 (`ISCC.exe` in `%LOCALAPPDATA%\Programs\Inno Setup 7`, not on PATH) | 2026-12-12 | Claude |
| Network | This PC reaches the internet through a local proxy client: Windows' proxy is `127.0.0.1:7897`, and names resolve to fake `198.18.x.x` addresses (TUN mode); the translators' HTTP clients use that proxy. A fresh connection to Microsoft Translator took 1.7-7 s (once over the 5 s connect limit: ConnectTimeout), later requests 0.3-2 s; xAI answered in 2.6-4.7 s, DeepSeek in 0.5-1.3 s. It drops some TLS handshakes (2 of 6 requests to Hugging Face on 2026-12-12: `SSLEOFError`), so network code retries. #7's keep-warm is worth its requests: after 150 s without a lookup the next takes 179 ms on the held connection, 977 ms on a new one (medians of 15, 2026-12-19); to explain a slow lookup, read `connections=` in the log's `lookup_answered` and `lookup_warmed` lines | 2026-12-19 | Claude |
| Milestone status | All six milestones passed and merged; v0.1.0 released 2026-12-13, v0.6.0 (the first signed one) 2026-12-30. Newest: v0.7.0, the saved audio's quality, released 2027-01-02, built from `e02514b`: 2,856 of 2,856 tests, the release check, the update from 0.6.2 and the self-update pass on `718ad50e...`. Text size (`ui/text_size.py`) goes only as far as `LARGEST_WINDOW` fits the screen, read at start. The installer works by keyboard (Sandbox, 0.6.1). Narrator, heard by Josh 2026-12-31: all clear to him after four rounds (2027-01-01). Each control says its name, then what it is for, as Hide does; new messages are announced, subtitle lines only readable (`ui/spoken.py`). Not checked for UX12: real people ([script](docs/watching-people.md)). Still BLOCKED at M4: Claude (Josh: don't use Anthropic for now) and OpenAI (no key). A microphone left on Windows' default follows Windows when unplugged; "Microphone disconnected" needs one chosen by name. Each release's evidence: `MEMORY-archive-history.md` | 2027-01-02 | Claude |
| Feature iterations waiting (PHASE 1, each its own task) | Speaking the subtitles, maybe later. From #2 ([PRD](docs/more-languages-prd.md)): a whole-sentence model for Arabic, Hindi, Turkish and Vietnamese (Nemotron until then); Japanese with Korean, 88.5% of Korean final lines in time (target 90%). An option to turn the translator off for the subtitles, originals only; lookups still translate (Josh, 2027-01-02). Replay a session's saved MP3 with its saved subtitles, together (Josh, 2027-01-02). Small and optional: a Traditional Chinese friends' guide, more interface languages. Other ideas wait as GitHub issues; a closed issue's leftovers are listed here | 2026-12-31 | Josh + Claude |
| Data folder | `D:\RealtimeSubtitles` (the PC's own disk), set by the user environment variable `RTS_DATA_DIR`; a checked copy of `E:\RealtimeSubtitles` (USB, read 5-7 MB/s: a model loaded in 2 min 20 s, from D: in 3-4 s), switched 2026-12-21 at Josh's request; E: is left as it was. Holds `models/`, `pc-test/` (recordings, reading script), `test-sets/` and `trials/`. A shell started before the variable changed must export it | 2026-12-21 | Claude |
| Audio devices | Windows default for recording and playback: Focusrite USB Audio. Recording endpoint "Analogue 1 + 2": 2 channels (Input 1, Input 2), 48 kHz, 24-bit. Also present: Realtek mic array (2 ch) and Intel display audio (playback, default for calls). Documents is local, not synced by OneDrive | 2026-12-09 | Claude |

## Decision Memory

*Confirmed decisions + rationale. Permanent; reversed = marked Superseded.*

Area-specific decisions, once built and tested, live verbatim in
[`MEMORY-archive.md`](MEMORY-archive.md); grep it before changing their area:

| Area | Archived decisions |
|---|---|
| Recognition and the PC test | M1 model and test WAV; M2 shortlist and test set; the reading script as reference text; PC-test code in the app package; Test my PC measures accuracy; recognition threads (Settings row 18); the speech models' folder (#2, row 25); Detect automatically and its suggestion; #2's design, languages and the model for each (English and Chinese: the small X-ASR); two languages at once (row 26); Japanese with Korean, a known miss |
| Capture and devices | Core Audio access through comtypes; hold to talk |
| Lines | Repeated-word cleanup; one sentence per line; echo guard similarity 0.6; line-closing silence 1.2 s; Settings Contract rows 9, 17 and 19; a comma cuts past 30 |
| Translation | Scheduling (3 workers, 10 s limit); free-quota pause; direction-rule tie; paid-translator prompt |
| Window and themes | M5 visual direction (Cinema Ink); M5 visual review; the arrow pointer and hover feedback (#3); source switches on the window (#1); left-aligned lines (#6); a narrow window's marks move below the buttons (#8) |
| Interface language | The Chinese key terms (#5); the interface language: TOML catalogs and `t()`, Follow Windows, Restart now (#5) |
| Selection translation | The design (#7): UI Automation, then copying asked first; the privacy check; the lookup translator; popup, history and lookups file; the copy offer asks each time; lookups' 30-minute keep-warm |
| Saved files | MP3 encoder (lameenc) |
| Settings | Reset to the defaults (#9); the user's presets (#10) |
| Packaging | Noto Sans SC kept out of git; two programs; third-party notices |

| Decision | Rationale | Alternatives Considered | Date | Agent | Status |
|---|---|---|---|---|---|
| Track the entry files, companion files and `MEMORY.md` in git | User choice: they get history, backup and sync across devices, and show publicly how the project is built | Ignore them (`GIT_WORKFLOW.md` A.2.1 default) | 2026-12-09 | Claude | Active |
| Default branch `main` | User preference | `master` (git's default on this PC; `init.defaultBranch` unset) | 2026-12-09 | Claude | Active |
| Publish the repository as open source on GitHub, with private data kept out of every tracked file and every commit | User request | A private repository | 2026-12-09 | Claude | Active |
| License: MIT, copyright holder `Josh-Chung` | Shortest and best-known; no planned dependency constrains the app's own license (a blind second opinion checked each one on 2026-12-09 and also picked MIT, rated close). The LGPL duties of PySide6/Qt and the MP3 encoder apply whatever the license (PK4). Watch: one GPL-only Qt module would force GPL-3.0 -- check each module's license before importing it (B5) | Apache-2.0 (runner-up: explicit patent grant, matches sherpa-onnx and others), MPL-2.0, GPL-3.0-or-later | 2026-12-09 | Claude | Active |
| Settings Contract confirmed: every default as listed in `docs/requirements.md`, microphone on Input 1 (values in `config/defaults.toml`) | User review after the start-up self-checks | Changing individual rows (offered row by row) | 2026-12-09 | Claude | Active |
| Concurrency: threads in one process; capture reads without PyAudioWPatch callbacks (M1 refinement: `CaptureStream.read_ready` reads only frames already available and polls every 10 ms, because WASAPI loopback delivers nothing while nothing plays and a waiting read could hang) | sherpa-onnx releases the GIL in decode calls and PyAudioWPatch in reads (source checked 2026-12-09), so both streams run in parallel without two copies of the runtime and model. Flip: if a device change (CA5) needs a PortAudio restart that interrupts the healthy stream for more than about 2 s, move only capture into a helper process. Measured 2026-12-09: a full PortAudio restart silences the microphone 0.68-0.81 s, so D1 holds; re-measured 2026-12-10 at M3 start, close to the microphone's first new frames: 0.08-0.11 s over 5 runs. The plug-in check stays at M3 | One process per stream; an asyncio core | 2026-12-09 | Claude (blind second opinion agreed, clear) | Active |
| Large data (models, PC-test files, test sets) lives in one data folder: `%LOCALAPPDATA%\RealtimeSubtitles` by default, or `RTS_DATA_DIR`; on Josh's PC that is D: since 2026-12-21 (E: before) | C: had about 15 GB free; the variable keeps the public repo free of drive names, and friends' PCs keep the default | Only PC-test data on E:; only the recordings and script on E: | 2026-12-09 | Josh | Active |
| Both streams share one loaded X-ASR model, each with its own sherpa-onnx stream state and thread -- a deviation from CA1's "its own recognizer" | Gate run (2026-12-10): two copies peaked at 1,537 MB, the whole app's 1.5 GB limit before the window and translator exist; shared 914 MB with identical text and lower RTF, CPU and lag. A blind Opus second opinion picked shared, rated clear, from sherpa-onnx's source; a stress test in `tests/recognition/test_candidates.py` decodes on two threads at once. Costs: one endpoint setting for both streams, switching a stream off frees no memory, a backlog on one stream slows the other | Two separate models; self-quantized int8 X-ASR (loses the publisher's pin); SenseVoice as default | 2026-12-10 | Josh | Active |
| Python 3.12 from python.org, per-user; uv (its own copy) locks hashed requirements with `python-preference = only-system` | The standard Windows build carries the least packaging risk with PyInstaller; uv gives one tool for the venv and the hashed lock, and the lock stays installable with plain pip | uv-managed Python (python-build-standalone; the close runner-up); pip-tools; Poetry | 2026-12-09 | Claude (user chose the interpreter source) | Active |
| A Qt-free core plus a thin Qt adapter (a GUI-thread QTimer drains a queue and emits signals) | Most milestone gates are headless pytest checks; the M1 sandbox exe and Test my PC reuse the core without a window | Core objects as QObjects using signals directly | 2026-12-09 | Claude (blind second opinion agreed, clear) | Active |
| Qt comes from `PySide6-Essentials` only (Core, GUI, Widgets), never the `PySide6` bundle | Qt states some add-on modules are GPL-only, which would force GPL on the app; the window, tray and settings need only Essentials; about 170 MB less to download (`docs/third-party-licenses.md`) | The full `PySide6` bundle (Addons, WebEngine, Pdf) | 2026-12-09 | Claude | Active |
| `MEMORY.md` keeps what any session could break without knowing: cross-cutting decisions (repository, license, stack, architecture, model, process), current facts and every rule. Area-specific decisions, once built and tested, and finished milestones' gate evidence move verbatim to `MEMORY-archive.md`, listed by area above | Josh, 2026-12-13: archive more at once, so it is needed less often; the file had passed 32 KB with every row protected | Move only the two decisions whose own docs hold them; raise the ceiling (an instruction-file change) | 2026-12-13 | Josh | Active |
| Fixed Error rows are archived in `MEMORY-archive-errors.md`, apart from `MEMORY-archive.md`'s decisions, gate evidence and old log lines | Josh asked for the split, 2026-12-19, the archive near 32 KB; BD-4 splits files by responsibility | Volumes by date, each table spread over files | 2026-12-19 | Claude | Active |
| Product details -- settings and defaults, hotkeys, menus, labels, layout, file formats, tuned values, which features exist -- are decided in this project directory (`docs/requirements.md`, each feature's URD and PRD, Decision Memory), not in the instruction files; no proposal for a detail (the entry files' "Who Decides What", `dfd75d7`) | Josh, 2026-12-19: "The instruction will not talk about the details any more. The details are going to decisions in this project directory." | A proposal to the manager for each detail (the way until 2026-12-19) | 2026-12-19 | Josh | Active |
| Gate evidence and old Cleanup Log lines are archived in `MEMORY-archive-history.md`; `MEMORY-archive.md` keeps decisions only (changes the two archive rows above in that part) | Josh, 2026-12-25: "go ahead to split"; the archive was near 32 KB; BD-4 splits by responsibility | Volumes by date | 2026-12-25 | Josh | Active |
| Performance targets' numbers are in `docs/requirements.md`; only Josh changes one, after seeing old and new (the entry files, 2026-12-25). Words of re-read languages: 1.5 s (SenseVoice), 2.0 s (Parakeet) | Josh wanted rules without numbers in the instruction files | A proposal for each number | 2026-12-25 | Josh | Active |
| At most two speech models are loaded: what each source's last choice needs; others are unloaded (changes the URD's "stays loaded until the app quits") | Every model kept took over the memory target | Keep all | 2026-12-25 | Josh | Active |
| Cohere Transcribe 2.0 nano (0.5B, Apache-2.0, 14 languages) is the next speech model to try, first for French and Korean, once a sherpa-onnx release after 2.0.4 runs it. Josh's films, against today's models: French words found 76% (68%), Korean errors 30.9% (33.9%), Japanese 32.6% (30.1%). In the way: no word times yet (sherpa-onnx issue 4520), 1,190 MB alone, repeats itself in Japanese songs | Josh, 2026-12-26: keep this on record (better cutting gained nothing, PRD F5) | Korean Zipformer 174M (35.0%, hardly any sentence marks); Qwen3-ASR (weak on phone calls) | 2026-12-26 | Josh | Active |
| A change to how Japanese, Korean or French is heard is measured on Josh's films and songs: `test-sets/films-and-songs` in the data folder (its README), private, never in the repository | Josh, 2026-12-25; clean sentences alone hid SenseVoice's invented lines | Clean sentences (FLEURS) only | 2026-12-26 | Josh | Active |
| No GitHub ruleset protects `main` for now; the `pre-push` hook is the guard. Do not propose one again until a second person joins | Josh, 2026-12-28: only he works on this repository | A ruleset with Restrict deletions and Block force pushes (`git-setup.md`, "Protecting `main`") | 2026-12-28 | Josh | Active |
| The tool's new name is EasyAcross, in Chinese 易达意 for the guide only ([URD](docs/rename-easyacross.md)); hidden addresses (settings and data folders, key entries, installer ID) keep the old one, so an update loses nothing. No repository may ever take the name `realtime-subtitle-tool` since the rename: that ends GitHub's redirect, which 0.1.0 and 0.2.0 need | Josh, 2026-12-29: people should think of easy communication; no product was found with the name | LinguaBridge, LinguaWay, LangWay and Interlines (each used by a language product), Glosswave (a rare word); 易客 (customer-management apps) | 2026-12-29 | Josh | Active |
| The microphone turning itself off ([URD and PRD](docs/microphone-off-by-itself.md)) is a state of the session, `QuietMicrophone.resting`, never written to the saved switch; what shows a source reads `_quiet.sources()`, not `settings["sources"]`. Never by default | Josh, 2027-01-01. Written to the setting, the next Start and a preset saved then would keep it off | Writing the setting; a warning before; turning on by itself (it hears nothing while off) | 2027-01-01 | Josh | Active |
| Audio quality ([URD and PRD](docs/audio-quality.md)): Speech, Films or Music; the file's 48 kHz copy is made after everything left out is silence, and the recognizer's copy leads its clock (`pipeline/full_copy.py`) | Josh, 2027-01-01: three choices, each showing kbps, mono or stereo, and size | Two choices; only one size of full sound; WAV or FLAC | 2027-01-01 | Josh | Active |
| A natural English voice reads lookups ([URD and PRD](docs/natural-voice.md)): Kokoro v1.0, full size, English only; Windows' voice for the rest, and for a sentence with a word it cannot say. The app hands it sounds, never text: sherpa-onnx leaves an unknown word out silently. Two known words read as one need a common joining word, so nothing is taught wrong. Parts share a second of words, joined where most alike. "Too slow" is silence heard, never making time; repeats do not count | Josh, by ear, 2027-01-02; capitals said as words are a list | Chinese by it too; the int8 model, slower than speech | 2027-01-02 | Josh + Claude | Active |

## Error Memory

*Failures, dead ends, invalidated information (a model name that changed, a
preset URL that moved, a device that refused shared mode). Permanent while
active; once `Promoted` or `Resolved`, moved verbatim to
[`MEMORY-archive-errors.md`](MEMORY-archive-errors.md) -- search it before work
where a past failure may matter.*

| Error | Context | Root Cause | Resolution | Date | Agent | Status |
|---|---|---|---|---|---|---|
| A stub-server test of connection reuse saw a new connection per request | `fix/translation-keep-alive`: the stub answered in HTTP/1.1, yet every reply said `Connection: close` | This PC has a proxy set in Windows; `httpx2` (trust_env) reads it from the registry and sends even 127.0.0.1 requests through it, and the proxy closes them. The real Microsoft requests go through it too | A stub test that depends on connections sets `NO_PROXY=127.0.0.1` (monkeypatch). Other stub tests pass through the proxy unharmed | 2026-12-14 | Claude | Active |
| A test cannot put a button under the mouse once a style sheet gives it a `:hover` rule | `fix/subtitle-button-feedback` (2026-12-18), PySide6 6.12.1: setting `WA_UnderMouse`, sending Enter, HoverEnter or HoverMove events, and `QTest.mouseMove(window.windowHandle(), ...)` all left `State_MouseOver` off; without the `:hover` rule `WA_UnderMouse` alone sets it | Inside Qt's style-sheet engine (Qt's `QStyleOption::initFrom` reads only `underMouse()`); not traced further | Test the rule by painting the button through its style with `State_MouseOver` added to its option (`test_an_enabled_button_deepens_one_step...` in `tests/ui/test_subtitle_window.py`); check the live window with a real mouse by hand | 2026-12-18 | Claude | Active |
| The re-reading trial missed most of a French song: its voice detector, fed sound boosted by a gain that followed each 0.224 s piece, heard voice in 17% of it (83% at a fixed gain); Japanese and Korean songs were not affected | 2026-12-25, #2's trial on Josh's three songs (scripts in the data folder, `trials/rereading-2026-12-21/songs`) | A fast-changing gain before the detector; Parakeet itself read 86-91% of the lyrics in plain 8-20 s pieces | A slow gain (0.9999 a piece) raised it to 63%: lyrics heard 69.5%, error rate 31% (today's app 39%). If re-reading is built, a song must not depend on the detector to be read | 2026-12-25 | Claude | Open |
| In a Korean film SenseVoice wrote "The." over music: 191 of 300 lines | #2, Josh's live test, 2026-12-25 | It was told no language, a choice made on clean sentences only | Told as it loads ([report](docs/pc-test-report.md), "A Korean film"). Lesson: test a recognition choice on a film with music too; sherpa-onnx's `set_config` breaks SenseVoice's sound settings | 2026-12-25 | Claude | Active |

## Operational Specification Rules

*Durable rules governing agent behavior across sessions. Permanent; corrected
in place. Agents' writable home for rules (instruction files are read-only).*

**Rule maintenance:** at the first session, replace the placeholder "(at
first session)" in the Added column with that date. Update immediately when a
rule is declared, identified, or corrected. Include a brief *Why* when not
self-evident. Conflicts with instruction files: surface to the user.

| # | Rule | Why | Added | Status |
|---|------|-----|-------|--------|
| 1 | UTF-8-safe editing with post-edit diff inspection | Prevents encoding corruption; saved files carry Chinese text | 2026-12-09 | Active |
| 2 | No emoji in logs, notices or saved files | Terminals, log readers and SRT players render them unreliably | 2026-12-09 | Active |
| 3 | Follow `.workflow-references/GIT_WORKFLOW.md` for all git operations | One source of truth for branching, commits and merges | 2026-12-09 | Active |
| 4 | Never report PASS for a test that did not run to completion | Strict pass reporting prevents false confidence | 2026-12-09 | Active |
| 5 | A model ID, base URL or price written into code or docs carries its source and date | Providers rename models and move prices; an undated value misleads (entry file B4) | 2026-12-09 | Active |
| 6 | The repository is public: no tracked file or commit holds a key, an email address other than the GitHub noreply address, a real name beyond the GitHub handle `Josh-Chung`, a local path containing the Windows user name, PC-test recordings or their reference text (kept in the data folder's `pc-test/`, outside the repository; `private/` stays gitignored for any stray copy), or saved session files | The user open-sourced the repo and asked to keep private info secure; enforced by `.gitignore` and `scripts/hooks/pre-commit` (turn on per clone) | 2026-12-09 | Active |
| 7 | Commit messages end with the `Co-Authored-By` line only -- never a `Claude-Session` link | The repo is public, and the link points to the user's private conversation (user choice) | 2026-12-09 | Active |
| 8 | `llms.txt` (format: llmstxt.org v2.1, checked 2026-12-09) lists every doc in the repo (`AGENTS.md` and `GEMINI.md` are covered by the `CLAUDE.md` entry only while byte-identical to it); a commit that adds, moves, renames or removes a doc, or changes the project status, updates it in the same commit | An index that names a missing file or a stale status misleads AI readers (Living Documentation) | 2026-12-09 | Active |
| 9 | In commands sent through the agent's Bash tool, a doubled backslash can reach the program as a single one, even inside a quoted heredoc; build a literal backslash with `printf '%s' '\'`, and keep regexes free of escaped backslashes (use `\S`-style classes instead) | It silently emptied a privacy-guard probe and broke a regex on 2026-12-09; both looked like passing or failing for the wrong reason | 2026-12-09 | Active |
| 10 | Generated lock files (`requirements.txt`, `requirements-dev.txt`) are exempt from the BD-4 32 KB ceiling: never split them and do not flag them | uv writes them, nobody edits them by hand, and `pip install --require-hashes -r` needs each as one file; `requirements.txt` reached 36.9 KB with the M4 packages (user choice, 2026-12-10) | 2026-12-10 | Active |
| 11 | Run tests that decode with the real model only while the app is stopped, or with Josh's OK | They share the CPU with a live session, which then falls behind (twice on 2026-12-12) | 2026-12-12 | Active |
| 12 | Never move Josh's real mouse pointer without his OK: no `QTest.mouseMove(widget, ...)` or `QCursor.setPos` in tests or probes; simulate with events, or ask him to check by hand | On Windows `QTest.mouseMove` with a widget moves the real pointer; a probe did so on 2026-12-18 while Josh was at the PC | 2026-12-18 | Active |
| 13 | A Python script that writes a repo file passes `newline="\n"` (`write_text(..., encoding="utf-8", newline="\n")`) | On Windows, Python otherwise writes every line ending as CRLF; `core.autocrlf=input` stores LF in the commit but leaves the working copy changed throughout (found 2026-12-18 on `MEMORY.md` and `llms.txt`) | 2026-12-18 | Active |
| 14 | Check the installer script by compiling with `--output-dir=` a folder under `.tmp/` (with `--no-compression`), never into `build/installer` | Inno Setup's compiler deletes the previous installer in its output folder when it starts, even with output off (`/O-`); on 2026-12-18 that deleted the local v0.1.0 installer (restored from the release; archived Error row) | 2026-12-18 | Active |
| 15 | A Bash command that runs tests and then stages or commits starts with `set -o pipefail`, so a pipe to `tail` or `grep` cannot hide pytest's exit code | On 2026-12-18 a test path that did not exist printed "no tests ran" (pytest exit 4), and `pytest ... | tail -1 && git add ...` staged the files anyway: `tail` succeeded | 2026-12-18 | Active |
| 16 | A `fix/` branch made while the app runs from this folder is built in a `git worktree` under the scratchpad: tests there run with `PYTHONPATH=<worktree>/src` and need the ignored `ui/fonts` copied in; then `git worktree remove` | The venv's editable install points at this folder's `src`, and switching branches here changes code under the running app (2026-12-19) | 2026-12-19 | Active |
| 17 | Run the full suite in five parts, two at a time: (1) `tests/ui` with `tests/app/test_controller.py`, `test_gui.py` and `test_check_clipboard_history.py`; (2) the files that load a model (`test_sentence_lines.py`, `test_stumbles.py`, `test_chosen_model.py`, `test_spoken_times.py`, `test_rereading_models.py`); (3) `test_main.py` and `test_no_text_on_disk.py`; (4) the rest of `tests/app`, with audio, infra, output, lookup and the files in `tests/`; (5) everything else. Parts 2 and 3 load the model: never both at once, and only as rule 11 says. The parts' counts must add up to the collected total. Never offscreen (`QT_QPA_PLATFORM`): hotkeys, fonts and selection fail | Part 1 shares one desktop (windows, hotkeys, keyboard), so it stays one process; part 2 takes 2.2 GB and 5 cores, and all five at once ran this 16 GB PC out of memory (2026-12-20). Two at a time: about 17 min, 11 of them part 2; with over 5.5 GB free, part 2 in two halves (`test_spoken_times.py` apart) takes 8 | 2026-12-20 | Active |
| 18 | Every release follows the release steps in `README.md`, including the signature and the self-update check, even though the instruction files' PK6 does not mention them. Never propose to the manager again: PK6's words on auto-update, or the name EasyAcross in the entry files' title and the save folder | Josh declined both, 2026-12-30: the instruction files stay general, and the project's documents decide the details. Without the signature the app does not list a version | 2026-12-30 | Active |
| 19 | Run the Windows Sandbox checks one at a time, stay with each, and close the `WindowsSandboxRemoteSession` it leaves (only the one it started) before the next | On 2026-12-31 four in a row in the background ran the PC out of memory: one Sandbox never started (a timeout with no file written, not the app's fault) and the last was stopped | 2026-12-31 | Active |
| 20 | A slider's or a hotkey field's purpose goes into its accessible name; for the other controls a description is enough | By ear, a changed description of these two was not heard, a changed name was (Josh with Narrator, 2026-12-31) | 2027-01-01 | Active |

---

## Write Rules

| Memory Type | Who Writes | Trigger (bound to the workflow) | Must Include |
|---|---|---|---|
| Project Memory | Human + agents | A fundamental fact is established or changes: Settings Contract or PRD confirmation, a scope-altering "Sync Docs" event, an environment fact (Python version, the PC's CPU, the devices in use, the chosen model) | Key, value, date, who established it |
| Decision Memory | Agents | Immediately after the user confirms a significant decision: Settings Contract, stack selection, the PC test's model choice, a provider or preset change, scope pivots, architecture changes | Rationale and alternatives considered |
| Error Memory | Agents | Immediately when a failure, dead end, or invalidated piece of information is confirmed: Step 4 root causes, QA findings, external facts that proved wrong | Root cause and resolution (or `Status: Open`) |
| Operational Rules | Human + agents | Immediately when the user declares a durable rule, an agent identifies one needed for future sessions, or an existing rule proves wrong or incomplete | The rule statement and a brief *Why* |

**Write discipline:**
- Write before "done" -- a task is incomplete until its memory row exists.
- One row per item, updated in place (never duplicate rows).
- Only decisions costly to re-derive; routine choices belong in commit
  messages.
- No transient content (session details, code diffs, progress notes, PC test
  numbers -- those live in `docs/pc-test-report.md`).
- **Status values:** Decision: `Active` / `Superseded by <date> <decision>`.
  Error: `Open` / `Resolved` / `Promoted (<where>)` (= a structural guard
  exists).

---

## Memory Cleanup Policy

Cleanup = condensing or marking, almost never deleting.

**Triggers:**
1. **Handoff (PHASE 2 Step 6):** mandatory consolidation
2. **Size ceilings:** rows -- Project 30, Decision 50, Error 30; bytes -- any
   table cell over 2 KB, or the file over 32 KB. Check both: a single 40 KB
   cell is one row on one line, so row counts report it as compliant
3. **Manual:** the user issues `MEMORY CLEANUP`
4. **Archive:** final pass, then freeze

**Per-category:** Project -- merge duplicates, keep newest, never delete.
Decision -- reversed = `Superseded`, chains of 3+ condensed to final; an
area-specific one, once built and tested, moves verbatim to the archive and
joins the area list. Error --
prevented = `Promoted (<where>)`; it and `Resolved` rows move verbatim to
`MEMORY-archive-errors.md`, on top of its table. An archive file nearing
32 KB is split by responsibility (BD-4), with Josh's OK. Rules -- update in
place, remove only on user instruction. Cleanup Log -- at each pass, the
earlier lines move to the log in `MEMORY-archive-history.md`, at its bottom.

**Protected (never touch):** `Active` decisions (moved verbatim, never
changed), `Open` errors, non-retired rules, rows referenced by open tasks,
the PRD or the Settings Contract.

**Audit:** one line per cleanup pass in the Cleanup Log. Targeted edits only.

---

## Cleanup Log

| Date | Action |
|---|---|
| 2026-12-31 | Size ceiling: the releases' evidence to v0.6.0 and the built features moved whole to `MEMORY-archive-history.md`, with the earlier lines here |
| 2027-01-02 | Size ceiling: the hold-to-talk decision moved to `MEMORY-archive.md` |
