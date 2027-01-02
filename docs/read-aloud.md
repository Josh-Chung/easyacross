# Read aloud: hear a lookup

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Issue #7
asked for it, and [selection-translation.md](selection-translation.md) left it
for later.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-29,** with a slower speed added (open
point 3). At the PRD review, the same day, Josh added the lookup history (open
point 1).

### The need

Issue #7 (Josh): "Maybe text to spell also." A lookup shows what a text means,
not how it sounds. Someone learning a language needs both: to say the word, and
to know it when they hear it.

Josh's choices (2026-12-29):

- **Lookups only,** in the popup and in the lookup history: "It's important
  for a learner." Speaking the subtitles, like a live interpreter, stays a
  possible later feature.
- **Windows' own voices first.** Natural voices, which need a download, can
  come later behind the same buttons (English: [natural-voice.md](natural-voice.md)).
- **During a session, subtitles stop listening while the voice reads,** or
  better: the app hears everything except its own voice, if a test shows that
  it works.

### Requirements

1. **Two speaker buttons for each lookup,** in the popup and in the lookup
   history window: one beside the selected text, one beside its translation.
   A click reads that text aloud, in the language
   it is in.
2. **Only a click reads.** Nothing is ever read by itself.
3. **The same button stops it.** So do the other speaker button, which then
   reads its own text, closing the window it was clicked in, clearing the
   history, a new lookup, and quitting the app.
4. **The whole text is read,** also where the popup shows only its first 6
   lines.
5. **The voice is Windows' own, on this PC,** and one that works without the
   internet. The text goes to no service for it, and the sound is never
   written to disk.
6. **No voice for the language:** the button is gray. Pointing at it says so
   and names the place in Windows' settings where voices are added. A voice
   added there works without restarting the app.
7. **During a session, the voice never becomes a subtitle,** nor a line in a
   saved transcript, from either source. While a source does not listen for
   this reason, the subtitle window says so with a mark, not by color alone.
   It listens again by itself when the voice ends, fails or is stopped.
8. **A saved audio file does not hold the voice,** so looked-up text does not
   reach the disk by that way (B1). The file keeps the session's time.
9. **The app changes no volume and no device.** The voice plays through
   Windows' default output, as loud as Windows is set.
10. **The buttons work by keyboard and have names for screen readers,** in
    English, Simplified and Traditional Chinese.

### Who and where

Everyone who looks up text, on every PC the app runs on; most of all people
learning a language.

### Success criteria

Checked by tests in seconds, with a stand-in voice, except where said:

- Each button reads its own text, whole, in that text's language.
- Every way of stopping in requirement 3 stops it at once.
- With no voice for a language, the button is gray and says why.
- In a session, a text read aloud gives no line in the window, the transcript
  or the translator's requests, and a line spoken after it is shown again.
- With audio saving on, the time of the reading holds none of the voice, and a
  sound after it is at its right time.
- However the reading ends, also by an error, the sources listen again.
- No request leaves the PC, and no file is written, because of a reading.
- **On Josh's PC, by ear:** English and Chinese lookups are read clearly; with a
  video playing and loudspeakers on, the voice does not appear as a subtitle.

### Open points (Claude's defaults; change any at review)

1. **The popup and the lookup history window.** Claude's default was the popup
   only; Josh added the history at the PRD review.
2. **The app picks the voice:** the one Windows uses for that language, with
   no list to choose from.
3. **Two speeds: normal and slow,** for learners. Claude offered it at the
   review, and Josh said yes.
4. **A text that mixes two languages** is read by one voice, that of the
   language the lookup found. Windows' Chinese voices also say English words;
   an English voice cannot say Chinese ones.
5. **The microphone too stops listening while the voice reads,** because
   loudspeakers carry the voice to it. The better way, if it works, frees only
   PC audio from the pause.

### Left out

- Speaking the subtitles (kept as a possible later feature).
- Natural or downloaded voices, and online ones: an online voice would send
  the text to one more service (B1).
- A hotkey for reading aloud.

### Boundaries and targets

- **B1:** touched, not widened. The text stays on the PC, the sound is not
  saved, and requirement 8 closes the way through the audio file.
- **B3:** the app plays sound for the first time. It opens the output in
  shared mode like any other program, and sets no volume and no default.
- Targets changed: none. Recognition does not change, so no PC test.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-29; built, with the changes the build
brought written in; tried by Josh with the packaged app the same day.**

Path A (build), on `feature/read-aloud`, each test seen failing before its
code.

### What was measured (Josh's PC, Windows 11 build 26300, 2026-12-29)

| Question | Result |
|---|---|
| Can the app hear everything but itself? | Yes, in 4 runs of about 2 s. Windows' process loopback, told to leave out this app, heard another program's tone at -34.0 dB, as ordinary loopback did, and the app's own at -180 dB: nothing |
| How long does it take to start? | 1 to 150 ms |
| What does it give when nothing plays? | Unbroken silence, where ordinary loopback gives nothing |
| Do Windows' voices work from the app's Python? | Yes. The first sentence was ready in 0.12 s (English) and 0.35 s (Chinese), later ones in about 0.02 s; 5,040 characters took 3.5 s |
| Is slow speech really slower? | Yes: at rate 0.7 a 3.4 s sentence lasts 4.7 s |
| How fast does Windows' simple player (`waveOut`) stop? | Within 12 ms |

Not measured yet: a reading of minutes, many readings in a row, a device
plugged in during one, output formats other than 48 kHz stereo, and the
packaged app. The build tests each.

Two threads that started PortAudio at the same moment crashed the test. So the
voice never plays through PortAudio, which a session restarts whenever a device
changes.

### Decision: how a session keeps from hearing the voice

**PC audio is captured as today, and through process loopback only while the
voice reads.** Where that is not available or fails, PC audio is silenced for
the reading instead. The microphone is silenced for every reading.

- **Why not process loopback all the time:** the whole product would rest on a
  path tested for seconds, for a button used for seconds. It is also not tied
  to one output (Microsoft's ApplicationLoopback sample page, updated
  2026-02-20, read 2026-12-29), while CA1 captures the default one.
- **Why not only silence:** a video's words during the reading would be lost,
  and Josh prefers the better way where it works.
- **Second opinion:** a blind reviewer picked the same, rated clear.
- **If the build's tests of the new way fail,** silence alone ships. It meets
  every requirement by itself.

### Features

**F1. The voices** (`speech/voices.py`; one reading at a time:
`speech/reader.py`)

- Windows' own voices, through `SpeechSynthesizer` and the package
  `winrt-Windows.Media.SpeechSynthesis` (4!10.0.28000.3231, MIT, PyPI,
  2026-12-12), from the family the app already uses. Its license is recorded
  before it is added (B5).
- The voice for a language: one of the region the language names (Canadian
  French), else Windows' default voice if it speaks that language, else the
  first that does. Simplified and Traditional Chinese each prefer their own region,
  and take the other when it is the only one. Cantonese takes only a Cantonese
  voice.
- The list is read again each time the popup or the history shows a text, so an added voice
  works at once.
- The text is made into sound in pieces of a sentence or so, the next while
  one plays, so a long text starts as fast as a short one. The sound stays in
  memory.

**F2. The player** (`speech/player.py`)

- `waveOut` from Windows itself, through ctypes: the default output, shared,
  no volume call. Stopping is at once.
- One reading at a time. Every end, by itself, by the user or by an error,
  goes through one place, which lets the session listen again.

**F3. The buttons** (`ui/read_aloud_buttons.py`)

- A speaker button beside the selected text and one beside the translation, for the popup and for each lookup in the history
  window (`ui/lookup_history.py`): one part, used by both. A reading one shows a stop sign, and its name changes with it.
- **Slow,** a switch in the bottom row of both windows, kept as one setting
  (`lookups.read_slowly`, off): rate 0.7. Changed in one, it changes in the
  other. It is on Settings, General too, where Restore defaults can put it
  back. A change applies from the next reading.
- Gray, with the reason on pointing and for screen readers: "Windows has no
  {language} voice. If it offers one, you can add it in Windows Settings: Time &
  language, Speech." The speaker is crossed out too, so gray is not the only sign.
- A click on a button does not take the keyboard from the program in front, as
  for the popup's other buttons.
- **In the history,** each lookup also keeps the languages of its two texts, in
  memory only like the rest of it (B1). Closing the popup does not stop a
  reading begun in the history, nor the other way round.

**F4. Which language a text is in** (`speech/writing.py`)

- The translation: the language it went into, which the lookup knows.
- The selected text: what Microsoft's translator found, when it is sure.
  Otherwise, and with the paid translators, which do not say, its writing:
  kana is Japanese, hangul Korean, Chinese characters Chinese, Latin letters
  English, any other the first language of that writing Windows has a voice for.
  **So with a paid translator a French text gets an English voice.**
- The selected text's button appears with the translation, or with the message
  that there is none.

**F5. The session stays deaf to the voice** (`pipeline/stream_worker.py`,
`audio/own_sound_left_out.py`)

- **Order:** each source asks after every read whether the voice may be in what
  it just read, and hands on silence if so. The voice says that it speaks
  before its first sound, so nothing has to wait for a confirmation, as first
  planned: a source that is late is silent, never wrong
  (`pipeline/own_voice.py`).
- **The new way opens as the button is clicked,** while the first sentence is
  still being made (`pipeline/two_ways.py`). In eight readings on Josh's PC it
  was ready within 16 ms, and the voice began after 93 ms at the earliest.
- **"Reading" is one shared state,** checked whenever a device is opened and
  before every piece of sound is handed on. So a device change, a source
  switched on, or a session started during a reading cannot let the voice in.
- **After the voice:** ordinary capture returns once the player has finished,
  and what it had stored is thrown away. The microphone waits a little longer
  for the room's echo: 0.3 s to begin with, set by a test on loudspeakers.
- **Time:** silenced sound is replaced by as many zeros, and at each change of
  way the stream is set to the session's clock again, so files keep their time.
- **Below Windows build 20348** (Windows 10 included), where Microsoft does not
  document the new way, PC audio is silenced.
- **An output with more than two channels** (surround sound) is silenced too:
  Windows refuses the new way in the format the app asks for (six and eight
  channels, 2026-12-29). Mono and stereo work, from 44.1 to 192 kHz.
- The new way opens in shared mode at the output's own rate and channels (B3).

**F6. The mark**

- A source that is silenced shows "paused while reading aloud" where the window
  shows its other states. PC audio on the new way shows none: it is listening.

**F7. Words and logs**

- Everything in English, Simplified and Traditional Chinese.
- The log says when a reading began and ended, how it ended, the language and
  the milliseconds. Never the text (B1).

### Known limits

- During a reading in a session, PC audio hears every output, not only the
  default one. A program playing on a second output could give a line then.
- What the user says while the voice reads gets no subtitle, also with
  headphones.
- Windows' voices are clear, not natural.
- The history holds the last 100 lookups of this run and is empty after the app
  quits, as before. Keeping it from day to day is a feature of its own.

### Order of work

1. F5's silence, alone: it is the fallback, and it works by itself.
2. F1, F2 and F4, then F3, F6 and F7: a complete feature.
3. F5's new way, with the tests the measurements above still miss. It stays
   only if they pass.
4. Guides, README, notices and the packaged app; then Josh's test by ear.

### Checks

- Each URD success criterion, in the suite, with a stand-in voice and player.
- The new way on the real PC with quiet tones: 3 minutes on end, 20 readings
  in a row, nothing playing, and a restart of the audio host during a reading.
  The app's own tone stays below -90 dB, and a sound after a reading is within
  50 ms of its time.
- Devices are as before (`--session`'s own check), and no file or request comes
  from a reading.
- The packaged app reads a lookup, and the full suite passes.

### Boundaries and targets

- Boundaries touched: B1, B3 and B5, none widened. Targets changed: none.
