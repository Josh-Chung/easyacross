# A natural voice for reading aloud

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-02.
[Read aloud](read-aloud.md) left natural voices for later.

## User requirements (URD)

**Status: confirmed by Josh, 2027-01-02; built, and accepted by ear, 2027-01-03.**

### The need

Lookups are read aloud by Windows' voices: clear, but not natural. Someone
learning English needs to hear how people really say it.

Josh's choices (2027-01-02):

- **By ear,** among samples of the same sentences: Kokoro's voice for English;
  Windows' own voice for Chinese, and for text that mixes the two.
- **On at first.** The download is offered at the first click that could use it.

### Requirements

1. **English text is read by the natural voice,** once it is downloaded. Every
   other language, and text that mixes English with another writing, is read by
   Windows' voice, as today.
2. **On at first, and never downloaded without a click.** The first click on a
   speaker button beside English text reads it with Windows' voice, as today, and
   offers the natural one, with the size of its download. Yes downloads it while
   the app stays usable. No is remembered, and it is not asked again.
3. **A setting** turns the natural voice on or off at any time, shows whether it
   is downloaded, and can download or delete it.
4. **No word is ever left out silently.** Numbers, dates, prices, percent signs,
   short forms such as ETF, and words such as "John's" are read. A sentence with
   a word the natural voice cannot say is read whole by Windows' voice.
5. **It starts soon:** a short sentence within about 2 seconds on Josh's PC once the
   voice is loaded, a long one within about 3.5, and then it reads without gaps. The
   first reading after the app starts may take about 3 seconds more. (It was 1.5
   seconds. Josh heard the joins between parts, compared five ways by ear, and took
   the later start for joins that cannot be heard, 2027-01-02.)
6. **It always reads something.** If the natural voice is missing, damaged or
   fails, Windows' voice reads instead. Where Windows has no English voice, the
   natural voice alone makes the button work.
7. **Everything read aloud does today stays:** only a click reads, the same button
   stops it at once, Slow works, and a session never hears the voice.
8. **The text stays on the PC.** After the download it needs no internet.

9. **The wait is comfortable** (Josh, 2027-01-02): the button shows at once that the
   sound is on its way, a click cancels, hearing the same again is immediate, and
   nobody waits longer than 8 seconds.

### Success criteria

Checked by tests, except where said:

- A list of English sentences with numbers, dates, prices, short forms and names
  is read by the natural voice, written down by the app's own recognizer, and no
  word is missing.
- A sentence with a made-up word goes to Windows' voice, whole and in order.
- With the download missing, stopped halfway or damaged, a click still reads.
- Nothing is downloaded before a yes; after a no, nothing is asked.
- A reading sends no request and writes no file.
- While a session runs, the performance targets still pass during a reading.
- **On Josh's PC, by ear:** English lookups sound natural, start soon enough, and
  have no gaps or missing words.

### Who and where

Everyone who looks up English text. A PC too slow to keep ahead of the voice goes
on with Windows' voice.

### Limits to tell the user

- The download is about 360 MB (corrected in the PRD), and the voice takes about 570 MB of memory while
  it is loaded.
- A word with two sounds can be said the wrong way: "read" in the past was.
- A reading can change from one voice to the other between two sentences.

### Open points (Claude's defaults; change any at review)

1. **One voice,** the American woman's voice of the samples (`af_heart`), with no
   list to choose from.
2. **The memory is given back** when nothing has been read for 10 minutes. The
   next reading then starts more slowly once.

### Left out

Natural voices for other languages, speaking the subtitles, online voices (the
text would go to one more service, B1), and copying a real person's voice.

### Boundaries and targets

- **B1:** touched, not widened: the text stays on the PC. **B5:** the voice model is
  Apache-2.0; the license of its word list is checked before building.
- Targets changed: none.

### What was measured

On Josh's PC, 2027-01-02, one run each, with the library the app already has
(sherpa-onnx 2.0.4):

| | Time to make 1 s of speech | Extra memory | English | Chinese |
|---|---|---|---|---|
| **Kokoro v1.0, full size** | 0.59-0.74 s | 568 MB | Yes | Yes |
| Kokoro v1.0, small (int8) | 1.6-2.2 s | 401 MB | Yes | Yes |
| Matcha zh-en | 0.05-0.11 s | 186 MB | Skips nearly every word | Yes |

- **The first piece:** 7 words took 0.99 s, a sentence of 19 words 2.68 s. Four
  threads in place of two gave 0.86 s and 2.31 s. Loading took 2.7 s.
- **Skipped without a word:** every number, `%`, `$`, NFT, ETF, "John's",
  Kubernetes. The app's recognizer wrote "On March 3, 2026, Bitcoin rose 4.5% to
  $98,250" down as "On March, Bitcoin rose". With the numbers written as words,
  it wrote down every word.
- Since version 2, the library looks words up in a list (about 178,000 English
  entries) and no longer contains espeak-ng, whose license is the GPL.

## Product requirements (PRD)

**Status: confirmed by Josh, 2027-01-02,** with a list of exceptions for words in
capitals.

Path A (build), on `feat/natural-voice`, each test seen failing before its code.

### What was measured for the plan

Josh's PC, 2027-01-02, with Josh's own EasyAcross open but idle:

- **The app can hand the voice the pronunciation itself,** not only text
  (`GenerationConfig.phoneme_codepoints`). With numbers written as words, NFT and
  ETF spelled out, and "'s" and "rollup" built from their parts, the app's
  recognizer wrote down every word of three sentences.
- **Unknown words are known before a sound is made:** Kubernetes and zkSNARKs were
  named as unknown, so their sentence can go to Windows' voice.
- **Reading the word list** (178,401 words) takes 0.28 s.
- **Each file can be downloaded alone,** from Hugging Face
  (`csukuangfj/kokoro-multi-lang-v1_0`, revision `8da34122`), and is the same,
  by SHA-256, as the one Josh heard: the model 325.6 MB, the voices 28.2 MB, the
  American word list 6.0 MB, the sounds' table and the license. **In all 360 MB,
  not the 330 MB the URD says:** that was the packed archive, which would need
  twice the room and brings files the app does not use.

### Features

**F1. What to say** (`speech/english_words.py`, no Qt, no sound)

- Turns an English sentence into the voice's own sounds, or names the words it
  cannot say.
- Numbers, ordinals, years, dates, times, prices, percent and common units are
  written as words first.
- A word is looked up; then tried as "'s", as two known words joined, or, in
  capitals, letter by letter. Anything left is unknown.
- Any two known words read as one would make "repriced" from "repr" and "iced", so
  one half must be a common joining word, such as time, list or chain. About 20
  everyday words the list lacks are added by hand, such as Ethereum and Microsoft.
- **A small list of exceptions** for words in capitals that are said as words, such
  as NASA, RAM and NATO, kept with the code (Josh, 2027-01-02). A text written all
  in capitals is read as words too.
- Text with letters of another writing is not for this voice.

**F2. The voice** (`speech/natural_voice.py`)

- Kokoro v1.0 through sherpa-onnx, two threads, `af_heart`, 24 kHz. Loaded at the
  first reading that needs it, given back after 10 minutes without one.
- Normal is speed 0.9, about 195 words a minute, as in lively talk: at 1.0 it was 210,
  the fast end of native speech (Josh, by ear, 2027-01-03). Slow is 0.7, about 145, as
  before. Windows' voice keeps its own normal speed.
- Its loudness is set to be near Windows' voice, so that a change between the two
  does not jump.

**F3. The reading** (`speech/reader.py`)

- Each sentence goes to the natural voice, or to Windows' when it has an unknown
  word or the natural voice fails. The order never changes.
- A long sentence is made in parts, each as long as the sound still waiting allows, so
  there is no gap. **Where there is a comma, colon or dash, the parts change there**, in
  the pause the voice makes by itself. Elsewhere **two parts share about a second of words** (Josh's idea,
  2027-01-02), and the sound changes from one to the other inside them, where they are
  most alike in sound and pitch (`speech/joining.py`). Plain cuts could be heard: 0.15 s
  of silence, and a pitch that began again, from 180 to 224 Hz in one sentence.
- No pause is ever inside the shared words: its length is not known, so the join missed
  its place and said words twice, in 3 of 16 readings (found by Josh, 2027-01-03).
- A part does not begin with a phrase shorter than a second where another comma is near:
  "the day," said first in a part sounded as if it did not belong (Josh, 2027-01-03).
- On a slow PC some silence cannot be helped. A phrase is begun only when its rest will
  be ready in time, so the silence falls before the sentence or at a comma.
- **The wait** is shown by three dots on the button, which fill in turn until the first
  sound; only then comes the stop sign. The voice is loaded when the mouse or the Tab
  key reaches the button. The last minute of speech stays in memory, never on disk, so
  a repeat starts at once. After 12 seconds of silence at the start, or 8 later,
  Windows' voice reads from that sentence on.
- Without a Windows English voice, an unknown word is said letter by letter.
- **A PC too slow** is known by the silence heard between the sounds of a reading: more
  than 2 s, and a quarter of its speech. The voice does not change for it. After three
  such readings in a row, those during a session left out, the natural voice rests for
  ten minutes, and Settings says why; then one more is enough. A repeat from memory does
  not count. (First it compared the making with the speech, changed voice in the middle,
  counted repeats, and rested until the app was opened again. A short sentence takes
  about as long to make as it lasts, so Josh's PC lost the voice after one text and two
  repeats: 2027-01-03.)
- Stopping is silent at once: the voice works on a thread of its own. A new reading clicked right after it can wait until
  the piece being made is ready, about 2 seconds at most.
- What keeps a session from hearing the voice (`pipeline/own_voice.py`) stays as
  it is, around the whole reading.

**F4. The offer**

- The first click beside English text reads it with Windows' voice, and the same
  window asks in a box of its own: "Hear English in a more natural voice?", then that
  it is free, downloaded once (360 MB), and reads on this PC without internet. The
  buttons are **Download voice...** and **Don't ask again**. Closing the window is not
  an answer: the question comes again at the next reading, once each time the app
  runs. (A single line with Download and No, thanks was not clear: Josh, 2027-01-02.)
- **Download voice...** uses the app's own download: size first, progress, cancel, go on
  where it stopped, each file checked against its SHA-256. The files live in the
  speech models' folder, and the uninstaller removes them.
- If Windows has no English voice, the speaker button offers the download instead
  of being gray.

**F5. The setting** (Settings, General, beside Slow)

- **Natural English voice**, on at first, with a help line: what it is for, its size
  and its memory. Under it: "Not downloaded", "Ready" or the reason it rests, and a
  button: **Download...** or **Delete...**, which asks first.
- Restore defaults and Reset know it. Neither deletes the files.
- Settings: `lookups.natural_voice = true`, and whether the offer was refused.

**F6. Words and documents:** both Chinese catalogs, both friends' guides, README,
the Settings Contract, the data flow diagram, the license record and notices (B5),
`llms.txt` and `MEMORY.md`.

### Known limits

- A word with two sounds gets the word list's first one: "read" is always said as
  in "to read", "live" as in "live music".
- A word in capitals that is not in the list of exceptions is spelled out.
- British spelling is read, with an American accent.

### What was measured once built

Josh's PC, 2027-01-02, the real voice and reader, into a player that keeps quiet.
The start times and pauses are from before the parts shared words:

- **Start, no session:** 0.9 to 1.2 s; with Slow, 1.7 s; the first reading, with the
  loading, about 4 s. No gaps.
- **Since the parts share words (2027-01-03, no session):** long sentences start in 2.4
  to 2.6 s, with Slow in 3.0 s, a repeat in 0.01 s, without a gap inside a sentence;
  between a short sentence and a long one, up to 1.1 s. The first reading after the app
  opens took 7.3 and 8.0 s on Josh's PC in use: 5 s of it is loading. On a PC another program
  keeps at 100%, the patience can run out.
- **As it is now (2027-01-03: parts change at commas, Normal is 0.9):** 18 readings of 14
  long sentences at the new speed, and 52 before it, were heard by the recognizer: no word
  twice, none missing. In a simulation of 15 sentences, once the app knows the PC's
  speed, no silence falls inside a phrase on a PC up to 1.4 times slower than this one
  when idle; at 1.7 times, 2.7 s in all. They start in 3.0 s on average, 4.8 s at most; at
  1.4 times, 4.2 and 6.8 s.
- **Beside a session with both sources talking** (2027-01-03, as it is now, 4 minutes):
  the session kept its targets: words in time 99%, lines 97%, CPU 32%, memory 1,046 MB.
  The reading itself waits: it starts in 2.0 to 7.4 s, with silences of 0.4 to 4.6 s
  between parts, in 11 of 30 places. Another program worked on the PC near the end.
- **No lost word:** 60 sentences were said and every word was there. Three first had
  a word not in the list, and were heard once it was added. Where the
  recognizer's text differed, it was its spelling or a mishearing.
- **How much it can say:** 95% of 19,633 sentences of technical English in Josh's field
  notes; the others go to Windows' voice whole.

### Order of work

1. F1 with its list of sentences: the part most likely to go wrong.
2. F2 and F3, with a stand-in voice, then the real one.
3. F4 and F5, then F6.
4. A test version for Josh's ears. Nothing is merged before that.

### Checks

- Each success criterion of the URD, in the suite, with a stand-in voice.
- **No lost word:** about 60 English sentences of the kinds people look up, read by
  the real voice and written down by the app's recognizer. Each word missing there
  is looked at by hand: the recognizer makes mistakes too.
- **Unknown words:** 20 sentences with names and made-up words all go to Windows.
- **Live, on Josh's PC:** start time, gaps, memory before and after, and a session
  with both sources during a long reading, against the performance targets.
- The network scan: nothing is sent during a reading; nothing is downloaded before
  a yes.
- The packaged app reads with the real voice; the notices list the model.

### Boundaries and targets

- **Boundaries touched: B1 and B5, neither widened.** Targets changed: none. PC-test
  impact: none; recognition does not change.
- No new package: the library is already in the app.
