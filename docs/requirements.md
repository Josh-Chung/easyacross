# Requirements

The product statement and the confirmed Settings Contract: version 1, and
what was added since.
The rules behind each row live in the entry file (`CLAUDE.md`) and the
companion files in `.workflow-references/`. The values the app loads are in
[`config/defaults.toml`](../config/defaults.toml).

## Product statement

1. **Captures** PC audio (WASAPI loopback of the default output device) and
   one microphone, as two independent streams that only listen.
2. **Recognizes** speech locally, free and live: English and Chinese,
   including both inside one sentence, and 14 more languages (issue #2,
   [more-languages-prd.md](more-languages-prd.md)). Tests on the user's own PC
   pick each language's model.
3. **Translates** each final online: Microsoft Translator's free tier by
   default; paid AI translation (Claude, or an OpenAI-compatible service)
   only when the user switches it on, with the estimated cost shown first.
4. **Shows** a floating, always-on-top window with each original line and
   its translation line beneath. **Saves** a transcript file (plain text or
   SRT) and an audio file (MP3) only when the user turns saving on.
5. **Never** sends audio off the PC -- only final subtitle text goes to the
   translator -- never switches to a paid provider by itself, and never
   changes a device setting (B1-B3).

## The main task

I want to get information in languages I don't follow well, through listening,
watching, reading and talking. I need to understand it now, without missing
what comes next. (Josh, 2026-12-30.)

**Listening, watching and talking** (a video, a meeting, a call):

| Step | What the person sees | When it goes wrong |
|------|----------------------|--------------------|
| 1. Opens EasyAcross; the speech has already begun | The subtitle window, with Start | Hidden or lost window: the tray icon, or the hotkey |
| 2. First time only: gets the speech model and enters a translation key | A window with the size and a Download button; Settings, Translation | A download that breaks off goes on where it stopped; without a key the original lines still show |
| 3. Presses Start | Start turns gray, Stop lights up | A missing or busy device is named, and the other source goes on |
| 4. Reads: the words as they are spoken, then the translation beneath | Lines moving up | Lines that cannot be translated are marked, and the original lines go on |
| 5. Presses Stop; it is finished | Start lights up again; what was saved is in the save folder | A crash keeps every line already saved |

**Reading** (a page, a chat, a picture):

| Step | What the person sees | When it goes wrong |
|------|----------------------|--------------------|
| 1. Selects the text and presses the hotkey, or draws a box around text that cannot be selected | A popup beside the text | Nothing could be read: the popup says why and offers another way |
| 2. Reads the translation | The text and its translation, with Copy and read aloud | A part looks private: it asks before anything is sent. No key: it says where to enter one |
| 3. Presses Esc; it is finished | The popup goes, and the program they were reading in has the keyboard again | The lookup is still in Lookups |

## Settings Contract

Confirmed by the user on 2026-12-09: every default as listed, with the
microphone on Input 1.

| # | Setting | Default | Rule |
|---|---------|---------|------|
| 1 | Languages to translate into | Your language: follow Windows' display language, or one of 154. Second language, for a line already in yours: English, or Off when yours is English. Settings from before issue #2 keep Simplified Chinese, with English second. Changed on the subtitle window, in the lookup popup and in Settings, Languages (2026-12-20, [more-languages-prd.md](more-languages-prd.md) F2, F3) | TR2, issue #2 |
| 2 | Translator | Microsoft Translator free tier (F0); paid translation off | TR4, B2 |
| 3 | Paid provider and model, if wanted | Claude (preset Claude Haiku 5.5, `claude-haiku-5-5`), or GPT (`gpt-6-luna`), Grok (`grok-4.3`), DeepSeek (`deepseek-flash`), Custom (base URL, model, key) -- each preset verified on its provider's pages 2026-12-10, with sources and prices in `src/realtime_subtitles/translation/presets.py` | TR5, B4 |
| 4 | How keys are provided | Typed into settings, stored in Windows Credential Manager; for Claude, an empty key uses the SDK's default credentials | TR9 |
| 5 | Microphone | Windows' default recording device, remembered by name | CA1 |
| 6 | Input channel | Input 1 on a multi-channel interface (Input 2 or Both on request) | CA2 |
| 7 | Sources | PC audio and microphone both on at Start | CA1, SE2 |
| 8 | Start a session at launch | Off: the app opens stopped | SE1 |
| 9 | Echo guard | On: containment similarity at least 0.6 within 5 seconds; a final under 4 words or characters is dropped only on a whole-line match; tuned 2026-12-10 on a speakers-on recording, then re-tuned 2026-12-11 with one sentence per line on, when Josh lowered the similarity from 0.8 to 0.6 ([pc-test-report.md](pc-test-report.md)); "mute microphone while PC audio plays" off | CA6 |
| 10 | Window | Dark glass theme, bottom center of the main screen, three line pairs, unlocked | DI1-DI3 |
| 11 | Hotkeys | Ctrl+Alt+S start/stop session; Ctrl+Alt+H show/hide the window; Ctrl+Alt+M microphone on/off, also while the window is locked or hidden (added 2026-12-18, [source-switches.md](source-switches.md)); Ctrl+Alt+T look up the selected text, with or without a session (added 2026-12-19, [selection-translation-prd.md](selection-translation-prd.md)); Ctrl+Alt+R look up text in a box drawn on the screen (added 2026-12-29, [screen-lookup.md](screen-lookup.md)) -- checked at registration, and a combination Windows refuses is reported for the user to replace | DI4 |
| 12 | Transcript saving | Off; when on, plain text on and SRT off | TF1, TF2 |
| 13 | Audio saving | Off; when on, one mixed MP3 per session. Audio quality: Speech (mono, 32 kbps, about 15 MB an hour), Films (stereo, 128 kbps, about 58 MB) or Music (stereo, 192 kbps, about 86 MB); a change applies from the next session (Josh, 2027-01-01, [audio-quality.md](audio-quality.md)) | AF1, AF2 |
| 14 | Save folder | `Documents\EasyAcross\`; whoever used the app before version 0.3.0 and chose no folder keeps `Documents\Realtime Subtitles\` | SF1 |
| 15 | PC test plan | A licensed public code-switching slice, about 5 minutes of the user's mixed speech, 5 minutes of PC audio; about 30-45 minutes of the user's time | RE4 |
| 16 | Clean up repeats and fillers | On, both sources: stumble repeats and the filler sounds 呃, um, uh, er, erm leave every line before it is shown, translated or saved; anything unsure stays (added 2026-12-10) | [repeated-word-cleanup.md](repeated-word-cleanup.md) |
| 17 | One sentence per line | On, both sources: each line holds one sentence; a comma cuts at once when the part before it is wider than 30 units (added 2026-12-14), and a sentence still wider than 40 is cut at its last comma that fits. Off: a line ends at the line-closing silence (row 19) or at 20 s at most (sherpa-onnx 2.0.4's default length limit, read from the installed library 2026-12-12). Switched in Settings (Sources, Recognition) or the tray; applies at once, at the end of the line in progress, so no word is lost or doubled; a note says it is better off for music, whose lyrics it cuts mid-phrase (added 2026-12-12). A re-read model's line, on: closes at a sentence end two readings agree on; off: ends at a pause, or past 9 s at its longest gap between words ([more-languages-prd.md](more-languages-prd.md) F5, 2026-12-25) | [one-sentence-per-line.md](one-sentence-per-line.md) |
| 18 | Recognition threads | 2: the CPU threads the speech model uses, shared by both sources (the PC test's setting on the design-target laptop). 1 for a PC that Test my PC finds too slow: it measures 2 threads with both sources, then 1 thread, then one source only, 10 minutes each, stopping at the first that passes, and offers that setting in one click (one source only: the user picks which to turn off). Only 1 or 2: nothing has shown more threads help. Changed in Settings (Sources, Recognition); read when a session starts. Chunk size stays at 480 ms, the only size this version ships (added 2026-12-12) | RE4, RE6, RE7 |
| 19 | Line-closing silence | 1.2 s: the silence after speech that closes a line, on either source -- X-ASR's default in sherpa-onnx 2.0.4, read from the installed library 2026-12-10 and again 2026-12-13. The app sets it itself each time the model loads, so a library update cannot change it. Not in Settings; read when a session starts. Kept at 1.2 s by Josh on 2026-12-13 after measured runs at 0.8 s and 1.0 s ([performance-report.md](performance-report.md)) (added 2026-12-13). A re-read model (issue #2: Japanese, Korean and eight European languages) ends its phrase after 0.6 s of quiet with no voice heard, the trial's value ([more-languages-prd.md](more-languages-prd.md) F5, 2026-12-25) | CA4, RE4, Step 3 |
| 20 | Interface language | Follow Windows: Simplified Chinese when Windows' display language is a Simplified Chinese one, Traditional Chinese when it is a Traditional one (Taiwan, Hong Kong, Macao), English otherwise; or English, 简体中文 or 繁體中文, chosen in Settings, General. A change applies at the next start, and Restart now is beside it. Names, device names, the subtitle text, logs, the console tools and the marks inside saved files stay as they are (added 2026-12-18, [interface-language.md](interface-language.md)) | Issue #5 |
| 21 | Read by copying | Ask first: when a program cannot share its selection, the lookup popup offers each time to read it by copying (default button No); Read it by copying copies this once, Always read it by copying sets Yes, and Settings, General changes it (Ask first, Yes, No) (Josh, 2026-12-19). Never in a terminal, an editor holding one, Kindle (Ctrl+C copies nothing there) or a program run as administrator. The copy is removed from clipboard history and the clipboard put back (added 2026-12-19, [selection-translation-prd.md](selection-translation-prd.md)) | Issue #7 |
| 22 | Tell when a copy pushes out a clipboard history entry | On: after a copy that pushed the oldest entry out of a full clipboard history (25 entries), the popup says so; its Don't tell me again turns this off, and Settings, General turns it back on (Josh, 2026-12-19) | Issue #7 |
| 23 | Save lookups | Off; when on, each translated lookup is added to `lookups_YYYY-MM-DD.txt` in the save folder: its time, the text and its translation, a part hidden from the translator saved as `[hidden]`; the file is only ever added to; it also turns on earlier days in **Lookups...**, stars and their review, whose cards are kept in `lookup_cards.json` beside the settings (2026-12-30, [lookup-study.md](lookup-study.md)); switched in the tray menu and in Settings, Saving (added 2026-12-19, [selection-translation-prd.md](selection-translation-prd.md)) | Issue #7 |
| 24 | Subtitle window shown | Always, when the user opens the app; when Windows starts it, only the tray icon (Josh, 2026-12-30; until then the window opened shown or hidden as it was left). Hidden and shown by the window's Hide button, the tray's Show subtitle window and Ctrl+Alt+H; a click on the tray icon, opening the app again and starting a session show it ([review-reminder.md](review-reminder.md) F6-F8) | Issue #7, review reminder |
| 25 | Speech models' folder | `models` in the data folder; another folder is chosen in Settings, Languages, or in the download window, and the models are copied and checked before it is used (added 2026-12-21, [more-languages-prd.md](more-languages-prd.md) F14) | Issue #2 |
| 26 | Two languages at once | Automatic: on a PC with 8 GB of memory or less, "Lighter"; with more, "More accurate". It matters only in a heavy mix: a language Parakeet hears on one source, and on the other one anything but English and Chinese. "More accurate" runs both models together; "Lighter" gives both sources Nemotron, with more mistakes. A source that is off does not count. One button switches it during a session (confirmed by Josh 2026-12-25, [more-languages-prd.md](more-languages-prd.md) F16) | Issue #2, Step 3 |
| 27 | Spoken language, each source | English and Chinese on English or Chinese Windows, Detect automatically otherwise; or one of 15 languages. Changed on the subtitle window and in Settings, Languages, also during a session; a model that is missing is downloaded only after a click ([more-languages-prd.md](more-languages-prd.md) F2, F5-F7) | Issue #2 |
| 28 | Read aloud slowly | Off: normal speed; on, 0.7 of it. The Slow switch of the lookup popup and of the Lookups window, and Settings, General: one setting for all three. Reading itself has no setting: it happens only on a click (added 2026-12-29, [read-aloud.md](read-aloud.md)) | Read aloud |
| 28 | Suggest a language while detecting | After three clear lines in a row in a language a re-read model hears; only a click switches. No setting ([more-languages-prd.md](more-languages-prd.md) F15, 2026-12-26) | Issue #2 |
| 29 | Back to the defaults | Restore defaults on each Settings page puts back that page; Reset all settings, on General, puts back every row of this table and the subtitle window's place, size and lock. Both show what will change and ask first. Never touched: keys, presets (row 30), the usage count, saved files, the speech models and their folder (row 25), Test my PC's results (Josh, 2026-12-26, [reset-settings.md](reset-settings.md)) | Issue #9 |
| 30 | Presets | None at first; the user's own only, up to 20, each a name and 15 settings: the languages, the sources, One sentence per line and the look. Picked from the subtitle window or the tray menu, applied at once; Back to previous settings returns to what no preset held. Saved, updated, renamed and deleted on the Presets page in Settings. Never held: the translator, saving, keys, hotkeys, devices, folders, the window's place (Josh, 2026-12-27, [presets.md](presets.md)) | Issue #10 |
| 31 | Review reminder | On, 12:00 noon: one Windows notice a day at most, at that hour or soon after a later start, with how many cards are due and never their text; none when nothing is due or a card was already answered that day, and none during a session (Josh, 2026-12-30, [review-reminder.md](review-reminder.md)) | Review reminder |
| 32 | Start with Windows | Off; on, the app starts in the tray only when the user signs in: no window, no session. Kept in Windows' own Run key, not in the settings file (Josh, 2026-12-30, [review-reminder.md](review-reminder.md) F5) | Review reminder |
| 33 | Tell me about new versions | On: once a day the app asks GitHub which versions are released, and one notice names a new one, never during a session. Nothing is downloaded or installed without a click; an installer runs only with the project's signature. Any version from 0.6.0 on can be chosen, an older one after a warning and a copy of the settings, presets and cards (Josh, 2026-12-30, [app-updates.md](app-updates.md)) | App updates |
| 34 | The microphone turns off by itself | Never; or after 5, 10 or 30 minutes without a line from it. For that session only: the Sources choice (row 7) stays, and the next Start opens it again. One message with Turn on; it never turns on by itself (Josh, 2027-01-01, [microphone-off-by-itself.md](microphone-off-by-itself.md)) | CA1 |
| 35 | Hold to talk | Off. On, a microphone that is off is heard while its key is down and 0.3 s longer; its device then stays open during a session, and what it hears with the key up is dropped in the capture thread. With the microphone on, the key does nothing. Key: Right Ctrl, or Right Alt, Right Shift, F8 or F9 (Josh, 2027-01-01, [hold-to-talk.md](hold-to-talk.md)) | CA1, DI4 |
| 36 | Natural English voice | On, but never downloaded without a click: the first English reading offers it (360 MB), and a No is kept. Until it is downloaded, and for a sentence with a word it cannot say, Windows' voice reads. Settings, General turns it on or off, downloads and deletes it (added 2027-01-02, [natural-voice.md](natural-voice.md)) | Read aloud |

Keys never go in this table, in `config/defaults.toml` or in any other file;
they go in Windows Credential Manager (TR9).

## Performance targets

Only Josh changes a number here (the entry file, "Who Decides What"). What
each one measures, and how, is in `.workflow-references/phase-2-execution.md`
Step 3 and `.workflow-references/audio-and-recognition.md` RE2 and RE4. The
numbers were the instruction files' own until 2026-12-25; those marked *new*
Josh agreed that day (issue #2, [more-languages-prd.md](more-languages-prd.md)
F5).

| Target | Number |
|---|---|
| Partial text | 90% of words within 1.2 s |
| Partial text, Japanese and Korean (SenseVoice-Small) | *new:* 90% of words within 1.5 s |
| Partial text, French and the other languages Parakeet hears | *new:* 90% of words within 2.0 s |
| Final line | 90% of lines within their limit: 2.5 s, or the line-closing silence + 1.2 s |
| Partial text in a heavy mix, "More accurate" (row 26) | *new:* 90% of words within 2.5 s in a language Parakeet hears, 1.6 s in Japanese and Korean |
| Final line in a heavy mix, "More accurate" | *new:* 70% of lines within their limit |
| Translation line | 90% of lines within 1.5 s |
| Endurance | 60 minutes |
| Load, on the design-target PC, an Intel i7-8550U laptop | average CPU at most 50%, peak memory at most 1.5 GB (1,536 MB) |
| Memory in a heavy mix, "More accurate" | *new:* peak memory at most 2.0 GB (2,048 MB) |
| Speed bar | real-time factor at most 0.5 per stream |
| Streaming chunk | 480-960 ms |
| Tie the default model wins | within 1 point |
| Lead another way of decoding needs over streaming | 3 points |
