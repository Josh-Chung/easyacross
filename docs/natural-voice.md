# A natural voice for reading aloud

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-02.
[Read aloud](read-aloud.md) left natural voices for later.

## User requirements (URD)

**Status: draft, waiting for Josh's review.**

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
5. **It starts soon:** within about 1.5 seconds on Josh's PC once the voice is
   loaded, and then reads without gaps. The first reading after the app starts
   may take about 3 seconds more.
6. **It always reads something.** If the natural voice is missing, damaged or
   fails, Windows' voice reads instead. Where Windows has no English voice, the
   natural voice alone makes the button work.
7. **Everything read aloud does today stays:** only a click reads, the same button
   stops it at once, Slow works, and a session never hears the voice.
8. **The text stays on the PC.** After the download it needs no internet.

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

- The download is about 330 MB, and the voice takes about 570 MB of memory while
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
