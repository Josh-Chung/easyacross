# More languages: product requirements

The PRD for GitHub issue #2. It answers the user requirements in
[more-languages.md](more-languages.md), the URD: "requirement N" and "URD
open point N" name the ones there.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-20.**

Path A (build), on `feature/more-languages`, one area at a time, each test
seen failing before its code. The risky part comes first: the speech models
are tested, and Josh decides on them, before any window is built.

### How it works, in short

```
PC audio ----> its model ----> finished line --+
                                               +--> which language? --> translator --> window, files
microphone --> its model ----> finished line --+        |
                                                        +-- already yours, second language Off: no request
```

- Each source has a **spoken language**, which decides its model.
- Every finished line goes into **your language**, or into your **second
  language** when it is already in yours.

### Features

**F1. The languages** (`translation/languages.toml`, `translation/languages.py`)

- One list, built from Microsoft Translator's languages method (read
  2026-12-20: 156 languages, 11 written right to left): code, direction, own
  name, and name in English, Simplified and Traditional Chinese. For 31
  languages Microsoft gives no Chinese name; they show their own name.
- **154 are offered.** Two are left out because the window cannot show them:
  Klingon in its own letters (Windows has no font for it) and Mongolian in
  its traditional script (written from top to bottom).
- **Variants count as one language** when the app asks "is this already
  mine?": Simplified and Traditional Chinese, Brazilian and European
  Portuguese, and so on. So Chinese speech is not "translated" from
  Simplified into Traditional; it goes into the second language, as today.
- Windows' display language gives the first value: `ja-JP` Japanese,
  `zh-TW`, `zh-HK` and `zh-MO` Traditional Chinese, `pt-PT` European
  Portuguese, a language not in the list English.

**F2. The settings** (`config/defaults.toml`, `infra/settings.py`)

- A new section replaces the fixed pair:

  ```toml
  [languages]
  translate_into = "follow_windows"  # or a code from the list
  second = "automatic"               # English, or Off when yours is English; or "off", or a code
  pc_audio = "automatic"             # or "en_zh", "detect", or one language
  microphone = "automatic"
  ```

- `automatic` for a source is English and Chinese on English or Chinese
  Windows, Detect automatically otherwise (URD open point 2).
- A second language that is the same as yours counts as Off.
- **An update changes nothing for people who already use the app.** When the
  new version first finds a settings file from an older one, it writes
  today's behavior into it: Simplified Chinese, with English as the second
  language, and English and Chinese for both sources. Otherwise an update on
  English Windows would stop translating English speech. Only a new user
  starts from Windows' language.

**F3. Which language a line goes into** (`translation/direction.py`)

One pure rule, tested on fixed lines:

| The line is in | It goes into |
|---|---|
| any other language | your language |
| your language | your second language |
| your language, second language Off | nothing: no request, no "not translated" mark |

How the app knows what the line is in depends on the source's setting:

- **English and Chinese:** TR3's count, unchanged.
- **One language:** that one.
- **Detect automatically:** F4.

**F4. Detect automatically** (`translation/provider.py`, `microsoft.py`,
`prompt.py`, `translator.py`)

sherpa-onnx does not pass on the language the model detected, so the
translator tells it.

- **Microsoft** gets the text without a source language, and its reply names
  the one it found. When that turns out to be the wrong direction, the text
  is sent once more, into the other language.
- **Which is tried first** follows the source's previous line, because a
  speaker usually stays in one language. So the second request, and its
  characters, come only when the language changes.
- **Only a confident answer counts.** Below a score of about 0.8 the first
  translation stays, and the remembered language does not change. The number
  is set in the build, on more one-word lines.
- **Checked live** on 36 fixed words and short lines (2026-12-20): 33 named
  correctly, with scores of 0.89 and up. The three misses ("No.", "Non.",
  "Ja.") scored 0.64 to 0.70. A request took about 0.19 s on an open
  connection.
- **Paid AI models** get both languages in their instructions: into the
  first, or into the second if the line is already in the first. With the
  second language Off they answer with a fixed mark instead, and the app
  shows no translation. The guard stays: the line is text, never
  instructions (TR5). They start the reply with a label for the language they
  used, such as [fr], which the popup's list needs (F8); the app takes it off
  before anything is shown.
- Both requests share the line's 10 seconds and three attempts (TR8), and
  both count toward the quota (TR7): by the length of the text, because
  Microsoft's replies no longer carried the header the app reads first
  (2026-12-20).
- **How it was decided:** Claude picked this; a blind second opinion picked
  the same and rated it clear. Left out: a language detector inside the app
  (a large download, weak on single words), and telling languages apart by
  their writing (東京 and 大丈夫 are Japanese written only in Chinese
  characters).

**F5. The speech models** (`recognition/models.toml`, `models.py`,
`sherpa_engine.py`)

**Revised by Josh, 2026-12-25,** after his A/B replay of three films and
three songs compared with their lyrics: the re-reading method for every
language a whole-sentence model covers.

| Spoken language | Model | How it hears | Download |
|---|---|---|---|
| English and Chinese | Small X-ASR (int8, 480 ms chunks), Apache-2.0 | Streaming | 134 MB |
| Japanese, Korean | SenseVoice-Small (int8) with Silero VAD, FunASR Model License 1.1 (Josh accepted it, 2026-12-25) and MIT | Re-reading | 240 MB |
| French, German, Spanish, Italian, Portuguese, Dutch, Russian, Ukrainian | Parakeet TDT 0.6B v3 (int8), CC BY 4.0 | Re-reading | about 672 MB |
| English alone, Arabic, Hindi, Turkish, Vietnamese, or Detect automatically | Nemotron 3.5 ASR (int8, 560 ms chunks), OpenMDW-1.1 | Streaming | 682 MB |

- **Re-reading:** a whole-sentence model reads the phrase still being spoken
  again every 0.67 s (Parakeet: about every 1.1 s), so its words show while
  people speak, and a word already shown may still change. A line closes
  when two readings agree on its sentence, at a pause, or at a quiet moment
  in a long phrase.
- **What it gained** (2026-12-21 to 12-25): errors on FLEURS sentences,
  whole sentences, Japanese 8.4% against 16.3%, Korean 7.9% against 10.0%,
  French 5.5% against 13.3%; in the app, reading while people speak, 11.1%,
  7.3% and 9.0%; lyrics heard right, Korean 75% against 25%; speech with no
  new text for over 2 s, French 5 s against 18 s in 2 1/2 minutes. What it
  costs: 16-22% of the characters shown change a moment later.
- **A song must not depend on the voice detector.** Fed sound whose
  loudness boost changed every 0.224 s, the detector heard voice in 17% of a
  French song (83% at a fixed boost), and most of the song was lost.
- **Arabic, Hindi, Turkish and Vietnamese** keep Nemotron while a
  whole-sentence model for them is looked for (Josh, 2026-12-25).
- **English on its own** goes to Nemotron (Josh, 2026-12-25): re-reading it
  with Parakeet gains 2.4 points (10.5% against 12.9% errors), and RE4 asks
  for 3. English and Chinese together stay on X-ASR, which beat SenseVoice on
  mixed speech in the PC test (10.0% against 15.5% errors).
- **How late words may show** (Josh, 2026-12-25): 90% within 1.5 s in
  Japanese and Korean, and within 2.0 s in the languages Parakeet hears;
  1.2 s, as before, wherever the model streams. In force
  since the numbers moved to [requirements.md](requirements.md),
  "Performance targets", that day.
- **Built 2026-12-25** (`recognition/rereading.py`): any sound louder than
  a floor keeps a phrase open, as voice does. On Josh's three songs, lyrics
  heard right rose from 55% to 60% (Japanese), 71% to 78% (Korean) and 70%
  to 91% (French), against the voice detector alone; computing rose too
  (to 0.42-0.58 s a second, two songs at once). One loaded
  copy of each model serves both sources; SenseVoice is told its language as
  it loads, so Japanese beside Korean takes two copies.
- **Music and noise** (Josh's Korean film, 2026-12-25): told no language,
  SenseVoice wrote "The." or "Yeah." over them. It is told now, and a single
  syllable where the detector heard no voice is not shown.
- **With one sentence per line off,** a re-read line ends at a pause (0.6 s
  of quiet), once no new word has come for 1.2 s though the sound goes on,
  or, past 9 s (7 s with Parakeet), at a recent gap between words. With it
  on, a line also closes at a sentence end two readings agree on; a partial
  is never cut early, since its words may still change.
- **Shown words a last reading takes back** (a cough, music) leave the
  window; nothing is translated or saved.
- The instruction files allow re-reading since 2026-12-25
  ([proposal](instruction-file-proposals-2026-12-20.md)).

- The model list gains what the new model needs: its chunk length, its blank
  penalty (2, as measured) and its spoken languages with their codes.
- The small X-ASR comes from sherpa-onnx's own release page as an archive, so
  the download learns to take the four files out of one. The archive is
  checked against the publisher's SHA-256, and each file against its own.
- Each model is loaded when a source needs it, on a thread of its own, and
  kept while either source's last choice needs it, also between sessions. One
  that neither needs leaves the memory before the next loads, so at most two
  are there (Josh, 2026-12-25). Loading one does not hold up the rest:
  another thread never waited more than 20 ms during a 139 s load from
  Josh's external drive (measured 2026-12-20).
- The line-closing silence (1.2 s) and the thread setting hold for both.
- **Two sources on the new model work half a step apart** (0.28 s), whenever
  each one starts. At the same moment they took 0.49 to 0.61 s of computing
  for each second of audio, over the limit of 0.5; apart, 0.34 to 0.36
  (measured 2026-12-20).
- **The new model's first step is 110 ms longer,** the extra sound it waits
  for, so each later step finishes on time.
- **People who already use the app** download the small X-ASR once after the
  update. The big one's folder (615 MB) is then no longer used. The app never
  deletes it; the download window names the folder and its size.

- **Where a phrase is cut** was tried again on Josh's films, 2026-12-26, and
  left as it was. Reading the same sound in clean pieces of 5 to 11 s heard
  about 3 points more words in French, 2 in Korean and none in Japanese: the
  most any cutting can give. Reading 3 or 6 s from before the phrase with it cost
  French 14 to 17 points; keeping more sound before the next word changed
  nothing beyond chance.

**F6. Changing the spoken language during a session**
(`pipeline/stream_worker.py`, `pipeline/session.py`, `app/live.py`)

- The source closes its open sentence as a line, then goes on with the new
  language. The other source does not notice.
- Recording goes on meanwhile, so a saved audio file has no gap, and times
  stay on the session's clock. What is said while a model loads gets no
  subtitles.
- Start works the same way: devices open at once, and each source begins as
  soon as its model is ready. Stop, PC and Mic answer during a load.
- **The model is not on this PC yet:** the download window opens with its
  size and asks. The source keeps its earlier language until the download is
  done, then changes by itself. Not now puts the earlier choice back.

**F7. The language button on the subtitle window** (`ui/language_menu.py`;
built 2026-12-26, its pictures confirmed by Josh)

- Beside Mic: **→ French**, the language lines go into. Its menu:

  ```
  PC audio: Japanese              >   English and Chinese
  Microphone: English and Chinese >   Detect automatically
  Translate into: French          >   Arabic, Dutch, English ... Vietnamese
  ```

- Translate into lists the 15 spoken languages and both kinds of Chinese,
  plus the one in use, then **All languages...**, which opens Settings.
- While a source's model loads, its row in the subtitle area says "Loading
  the speech model...", where its words will appear.
- Locked, the window has no buttons, as today; Settings has every choice.
- **Japanese has no "less accurate" mark** (planned 2026-12-20): it has a
  better model since step 6a, and Josh found it good (2026-12-26).
- **Detect automatically has a note,** here and in Settings: "Choosing the
  language is more accurate." (Josh, 2026-12-25). Detect always uses
  Nemotron, never the more accurate re-read models.
- The button names only the language lines go into: each source has a spoken
  language of its own (Josh, 2026-12-26).

**F8. The lookup popup** (`ui/lookup_popup.py`, `app/lookups.py`; built
2026-12-26)

- A list beside **Copy** shows the language the text was translated into.
  Another choice translates the same text again at once.
- It changes the setting that was used: your language, or the second one when
  the text was in yours.
- The text sent again is exactly the text sent before, so a hidden private
  part stays hidden (B1).
- Second language Off and text in your language: "This text is already in
  French." The list then offers a second language.
- The list is hidden while the popup reads the selection, asks about copying
  or asks about a private part.
- English and Chinese lookups stay as quick as today: when TR3's count says
  the text is Chinese and Chinese is yours, the second language is tried
  first.
- A text that could be either language, such as "OK 好", goes into your
  language when the translator is not sure. Until now it went into the
  interface's language (#7); your language is the closer rule now that there
  is one.

**F9. Settings → Languages** (`ui/settings_languages.py`; built 2026-12-26)

- **Spoken language:** PC audio and Microphone, with F7's note beside
  Detect automatically.
- **Translate into** and **Second language:** lists you can type in to
  search.
- **Speech models:** each with its size and whether it is downloaded.
- A note when the two sources hear different languages (F10, echo guard).

**F10. Lines, echo guard and cleanup** (`pipeline/`)

- **One sentence per line** also ends a line at the Arabic ؟ and the Hindi ।,
  and may cut at the Arabic ، and ؛. In the new model's languages, a period
  after a number ends nothing at once ("am 3. Oktober").
- **Width:** a Japanese or Korean character counts 1, as a Chinese one does;
  a word in any other script counts 2, as an English one does. English and
  Chinese lines are cut exactly as today.
- **The echo guard** compares the same units, so it works in every language
  when both sources hear the same one. **When they differ, it cannot:** with
  loudspeakers, a microphone set to English and Chinese writes nonsense from
  a Japanese video. The Languages page then says so, and names the two ways
  out: headphones, or **Mute the microphone while PC audio plays**.
- **Cleanup of repeats and fillers** runs for English and Chinese, and for
  English alone. In other languages it would cut real words (French "nous
  nous levons").

**F11. Every script readable** (`ui/typeface.py`, `ui/subtitle_window.py`;
built 2026-12-26)

- Windows' own fonts are named for each script, from Microsoft's font list
  (read at build time). Left to itself, Qt picked Adobe fonts for Korean and
  Hindi on Josh's PC, which other PCs do not have.
- The bundled font lacks some Turkish, Czech, Polish and Ukrainian letters,
  so a text with one of them, or in Cyrillic or Greek, is drawn whole in
  Segoe UI: two fonts never mix inside a word.
- Lines written right to left start at the right edge; the PC and Mic tags
  stay on the left. The popup, the history and Settings do the same.
- Saved files hold the text as it is, in UTF-8.

**F12. Test my PC** (`pctest/test_my_pc.py`, `app/test_my_pc_command.py`,
`ui/test_my_pc_window.py`; Josh, 2026-12-26; built that day)

- The window asks what to test: **English and Chinese**, as before, or **My
  languages**: what the user chose for PC audio and the microphone, each on
  the model the app hears it with. It starts on My languages where one of them
  is not English and Chinese. On the command line: `--my-languages`.
- Too slow, it tries 1 thread, then the slower source alone: up to three
  runs, 30 minutes. In a heavy mix (F16) whose first run found the PC short of
  memory, with 90% or more in use, one lighter model is tried first, if it is
  on the PC. The advice is applied in one click.
- It reports speed, processor and memory. It gives no error rate, because the
  test recording is Chinese and English.
- **Lighter saves memory, not time** (2026-12-26, 37 s a run, French with
  Japanese, More accurate against Lighter): RTF 0.38 and 0.27 against 0.53 and
  0.51 on half of the dev PC's processor, 0.68 and 0.55 against 1.05 and 1.20
  on a quarter. So it is suggested only where memory is short, here and in the
  falling-behind notice; elsewhere the notice advises turning one source off
  (Josh, 2026-12-26).

**F13. Words and docs**

- A new wording area, `languages.toml`, in both Chinese scripts. Josh
  reviews the new key terms first, as for #5 and #7.
- `docs/requirements.md`: row 1 (the pair) becomes your language and the
  second language; new rows for the spoken languages; row 19 names both
  models.
- The README with its roadmap, both friends' guides, the data flow diagram,
  `llms.txt`, and the third-party notices: every model file (OpenMDW-1.1,
  the FunASR license, CC BY 4.0 for Parakeet, MIT for Silero VAD), and
  FLEURS (CC BY 4.0) as a test set.

**F14. The folder the speech models are kept in** (asked for and built
2026-12-21; `app/model_folder.py`, `ui/model_folder.py`)

- **Why:** from a slow USB drive, one model took over two minutes to load;
  from the PC's own disk, four seconds. And a full C: drive has no room.
- **Where to choose it:** Settings → Languages → Speech models, and the
  download window, so a new user can choose before anything is downloaded.
  **Browse...** picks a folder, **Default folder** goes back to `models\`
  in the data folder.
- **The app never loses a model by it:** the models it has are copied, each
  file is checked against its SHA-256, and only then is the new folder used.
  A copy that fails or is stopped changes nothing.
- A folder that already holds the models is used at once. Picking a whole
  data folder means the `models\` inside it.
- **The old files stay.** The page names their folder; only the user deletes
  them.
- A folder in OneDrive gets a warning: OneDrive would upload the models, and
  may remove them from the PC.
- A download and a copy never run at the same time.
- **Uninstalling** removes the app's own files from the chosen folder by
  name, and nothing else in it (PK2).
- Only the models move. Logs, recordings and test sets stay in the data
  folder. The developer tools look for their candidate models in the chosen
  folder too, and the app copies only its own two.

**F15. A better model is suggested while detecting** (Josh, 2026-12-25; its
details agreed and built 2026-12-26: `pipeline/line_language.py`,
`app/language_offer.py`, `ui/offer_bar.py`)

- With Detect automatically on, when a source's lines are clearly in a
  language that a re-read model hears (F5), the app asks: "This sounds like
  Japanese. Switch for better accuracy?", naming the source. One click
  chooses that language (F6), its model's download first if it is missing.
  Nothing changes without the click.
- sherpa-onnx does not pass on the language Nemotron detected, so the app
  works it out on the PC from the lines' text: letters for Japanese, Korean,
  Russian and Ukrainian, common small words for the others.
- Clearly: three clear lines in a row from that source. A short or mixed line
  neither counts nor breaks the row.
- It shows in one row under the window's buttons, with Switch and No. Where
  the window is locked or hidden, a Windows notice asks, and a click on it
  switches.
- No holds for that source and language until the app closes. Unanswered, the
  row goes after 20 seconds and does not come back in that session.
- Nothing is asked where the lighter model would go on hearing it (F16).

### The PC test (RE4), first

On Josh's laptop, mains power, the app closed. Nothing for Josh to record:
his mixed speech from 2026-12-10 is still in the data folder.

1. **Three runs of 10 minutes** at the live pace: the small X-ASR on both
   sources; the new model on both; one source on each. Limits: 0.5 s of
   computing for each second of audio, 50% CPU, 1.5 GB.
2. **Accuracy:** the small X-ASR on the public slice and Josh's speech,
   against the big one's 169 errors in 1,684. The new model on FLEURS in
   Japanese, Korean, French and English, with the language chosen and
   detected.
3. **Delays:** 90% of words on screen within 1.2 s of being spoken (Step 3's
   target), with the new model's longer chunks.
4. **First words after a pause:** at least 80% right in Japanese, Korean and
   French. At best it is 72% today, and 58% in Japanese. To try, in this
   order: quiet noise instead of pure silence between sentences; keeping the
   model's memory across a pause instead of clearing it; giving it the last
   second before the speech again.

**Then Josh decides,** with the numbers, before anything else is built. If
the first words stay under 80%, or a limit is missed, nothing goes further
without Josh's word.

**Decided (Josh, 2026-12-20,
[the numbers](pc-test-report.md#more-languages-issue-2-measured-2026-12-20)):**
the small X-ASR for English and Chinese, and the new model for the rest, with
Japanese marked as less accurate. A blind second opinion made the same
choice.

**One rule needs Josh's reading there.** RE4 says: "among candidates that
pass the speed bar, the lowest mixed error rate wins. The default wins a tie
within 1 point, or any unclear result." The two X-ASR sizes are so far within
half a point (103 and 108 errors in 1,057), which would keep the big one.
But with the big one beside the new model, memory reached 1,497 MB without
the app's window, so the app would pass Step 3's limit ("memory at most
1.5 GB"). Both cannot hold. Claude's reading: the memory limit comes first,
so the small one is the only candidate that fits. Josh agreed; the rule's new
words were [proposed](instruction-file-proposals-2026-12-20.md), and RE4 has
said so since 2026-12-25.

### Affected milestones, and the checks each gate gains

- **M2** (models): the three runs, the error rates and the first words in
  `docs/pc-test-report.md`; a wrong checksum refused for the archive and for
  each file in it; a fixed clip in Japanese, Korean and French within its
  recorded error rate.
- **M3** (live): a source changes language in a running session, and the
  other loses no line; times at capture stay within 50 ms of the session's;
  Stop answers during a load; English and Chinese cut examples unchanged,
  with new ones for the other scripts; an echo dropped in Japanese.
- **M4** (translation): F3's table on fixed lines; with a stub: a request
  with no source language, the second request only on a wrong direction, both
  counted, none when the language is yours and the second is Off; the AI
  prompt in each case. Live with Microsoft: one line each in Japanese,
  Korean and French.
- **M5** (window, settings, files): a change in the window, the popup or
  Settings shows in the other two; a popup change sends the same text once,
  hidden parts still hidden; an update keeps today's languages; no character
  without a font in a line of every offered language; right-to-left lines at
  the right edge; every new label fits in all three interface languages. The
  B1 disk scan and the key scan run again.
- **M6** (release): every model in the third-party notices; none in the
  installer.
- **Step 3:** the delay and load targets again, with one source on each
  model, for the whole app.
- **Step 5:** the network scan finds one new address, sherpa-onnx's release
  page on GitHub for the small X-ASR, Parakeet and Silero VAD, and only
  after the user clicks Download. Nemotron and SenseVoice come from Hugging
  Face, as today's model does.

### Boundaries touched: none

- **B1:** recognition stays on the PC; only final subtitle text and picked
  text go out, as today.
- **B2:** nothing switches provider.
- **B4, B5:** names, sizes, licenses and the language list carry their source
  and date.
- **B6:** this is its own task. The graphics chip stays out.

### Tests start from

- FLEURS clips in Japanese, Korean, French, English and Chinese (CC BY 4.0,
  204 MB, in the data folder; never in the repository).
- The project's Chinese-English slice and Josh's recorded speech, as before.
- The M4 stub translator servers, with a detected language in the reply.
- Fixed lines in each writing system, for cutting, widths, fonts and
  direction.
- Stub engines that load slowly, for changes during a session.

**F16. Two languages at once** (confirmed by Josh 2026-12-25;
`app/two_models.py`; its buttons built 2026-12-26, named **Lighter**)

- A heavy mix is a language Parakeet hears beside a model other than the one
  for English and Chinese. With both models it took up to 1,917 MB, and some
  lines came late ([pc-test-report.md](pc-test-report.md)). Every other mix
  passes the usual targets and is left alone.
- **The choice** (Settings Contract row 26): Automatic, More accurate, or
  Lighter. Lighter gives both sources Nemotron: 13.3% errors in French
  against 9.0%, 16.3% in Japanese against 11.1%. It passes the usual targets, at 1,080 MB.
- **One button on the subtitle window,** Lighter, shown only while a heavy mix runs,
  switches both ways; Settings and the tray menu have the choice too, since a
  locked window takes no clicks. The falling-behind notice offers it, once a session, where memory is short (F12). The app
  never switches during a session by itself: only a click, or a change of
  language or source that begins or ends a heavy mix, does.
- Switching closes the open line, then waits for the model. One that is not
  on the PC is downloaded first, as in F6.
- **A source that is off does not count.** Switching one off changes nothing
  for the other until a language changes or the next session: a microphone
  muted for a moment must not reload a model.
- "More accurate" has limits of its own in a heavy mix
  ([requirements.md](requirements.md), "Performance targets").

### Build order

1. The PC test above. **Stop: Josh decides on the models.** Done 2026-12-20.
2. (Done 2026-12-20.) Two splits, with no change in behavior, because the files are nearly at
   the 32 KB limit: the window's buttons into `ui/window_controls.py`, and
   their tests out of `tests/ui/test_subtitle_window.py` (43 bytes left).
3. (Done 2026-12-20.) The language list, the settings, and F3's rule.
4. (Done 2026-12-20.) Detecting through the translators.
5. (Built and measured 2026-12-21; the videos are still to come.) Two models
   in the app: loading, downloading, changing during a session.
   Then the 10-minute run with both sources on the new model again, in the
   app; and **Josh plays a Japanese, a Korean and a French video** before
   anything is drawn, because the PC test used only clean sentences read
   aloud.
6. (Done 2026-12-21.) Lines, echo guard and cleanup in other scripts.
6a. (Built 2026-12-25.) Re-reading in the app (F5): SenseVoice and Parakeet,
   their downloads with Silero VAD, the Languages page's four models. Then
   the RE4 speed bar with both sources for 10 minutes, the partial and load
   targets, FLEURS and the songs again; then **Josh plays videos and songs**.
6b. (Built 2026-12-26.) The suggestion while detecting (F15).
6c. (Built 2026-12-25.) Two languages at once (F16), without its buttons.
7. (Built 2026-12-26: the pictures, the buttons, the tray switch and the
   Settings page, F7, F9 and F16; the popup's list, F8;
   fonts and right-to-left, F11.)
8. Test my PC, words, docs, the full test suite, the built app.

### How it is checked by hand (Josh)

- A Japanese, a Korean and a French video, with the language chosen and
  detected.
- An English and Chinese session, to feel that nothing got worse.
- Changing both languages on the window during a video, and the language in
  the popup.

### Open points (Claude's defaults; change any at review)

1. **An update keeps Simplified Chinese and English** for people who already
   use the app; only new users start from Windows' language (F2).
2. **154 languages instead of 156** (F1).
3. **The popup's list changes the language that was used:** yours, or the
   second one when the text was already in yours (F8).
4. **Sources in different languages with loudspeakers:** a note, and no
   automatic muting. Muting by itself would lose your own words in a call
   with headphones (F10).
5. **The window's menu holds 17 languages;** the rest are one click further,
   in Settings (F7).
6. **The two file splits** in step 2 are part of this plan.
7. **English on its own uses Nemotron** (F5, 2026-12-25; Parakeet at first);
   English and Chinese together stay on X-ASR.
