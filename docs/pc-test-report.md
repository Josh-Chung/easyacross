# PC test report

The PC test chooses the recognition model on the target PC
(`.workflow-references/audio-and-recognition.md` RE4). This report holds every
candidate's numbers. `MEMORY.md` holds only the chosen model, the date and a
link here.

**Status: done (2026-12-10).** The gate run passed. RE4's decision rule
picked X-ASR-zh-en, the default, and Josh approved it, with one loaded model
shared by both streams. A second test, for
[more languages](#more-languages-issue-2-measured-2026-12-20), chose two
models that take over when issue #2 is merged.

## The PC

Intel Core i7-8550U (4 cores, 8 threads; the spec's design target), 15.9 GB
RAM, Windows 11 Pro build 26300. Two threads per recognizer, 480 ms chunks.

## Candidates (RE3)

Licenses and sources are in [third-party-licenses.md](third-party-licenses.md);
file pins are in
[`models.toml`](../src/realtime_subtitles/recognition/models.toml).

| Key | Model | How it decodes | License |
|---|---|---|---|
| `x-asr-zh-en-480ms` (default) | X-ASR-zh-en, streaming, 480 ms chunks, float32 | Streaming: partials and finals | Apache-2.0 |
| `zipformer-bilingual-zh-en-2023-02-20` | sherpa-onnx bilingual zh-en streaming Zipformer, int8 encoder and joiner, plus the CT-Transformer zh-en punctuation model (int8) | Streaming: partials and finals; punctuation added to finals | Apache-2.0 (both) |
| `sense-voice-small-2024-07-17` | SenseVoice-Small, int8, with Silero VAD | Phrase by phrase: finals only, one language guess per phrase | FunASR Model License 1.1 (tested only; shipped only if it wins and Josh then accepts it); Silero VAD MIT |

## Test set

| Part | What | Reference text |
|---|---|---|
| Public slice | 67 "mixed" clips from ASCEND's test split (every 5th in clip-id order), 300.6 s of speech, 367.6 s with gaps; cut by [`tools/make_ascend_slice.py`](../tools/make_ascend_slice.py) | ASCEND's own transcripts: 1,057 tokens |
| Josh's own speech | The reading script read on Focusrite Input 1, recorded with `--record 330` on 2026-12-10: 328.3 s | The reading script, marked by Josh to match the recording (a deviation from RE4 approved by Josh): `~~words~~` were not said, `==words==` were added. The recording stops in line 40, so the rest of the script is struck: 627 tokens |
| PC audio | 300.0 s of typical PC audio, recorded on 2026-12-10 | None: played for load only |

The recordings and their reference text stay in the data folder's `pc-test/`,
never in the repository (B1).

## Method

- **Mixed error rate:** each Chinese character and each English word is one
  token; errors are the edit distance to the reference; punctuation, letter
  case and full-width forms do not count
  ([`scoring.py`](../src/realtime_subtitles/pctest/scoring.py)). Each
  recording is scored whole against its whole reference.
- **Real-time factor:** recognizer busy time over audio time, per stream,
  with both streams running at once
  ([`speed.py`](../src/realtime_subtitles/pctest/speed.py)). The gate feeds
  audio at the live pace; "fast" runs feed it as fast as possible, which
  loads the CPU harder than a real session.
- **Streams:** each stream repeats its recordings, 2 s apart, for 10
  minutes, never stopping before its first pass ends; only the first pass is
  scored. Until 2026-12-12 a stream played on to the end of a pass, as in
  the gate run: the microphone stream played Josh's speech, then the public
  slice (699.9 s); the PC-audio stream played the PC audio twice (604.0 s).
- **CPU and memory:** each candidate runs in its own process; CPU is the
  process's share of all 8 logical cores; memory is its peak working set,
  which includes Python and the loaded test audio (loading both recordings
  alone peaks at 201 MB).
- **Decision rule:** RE4's, as code
  ([`runner.py`](../src/realtime_subtitles/pctest/runner.py) `decide`).
- **Command** (the paths are the data folder's recordings and script):

  ```sh
  python -m realtime_subtitles.pctest --minutes 10 --own-speech <voice.wav> --own-reference <reading-script.md> --pc-audio <pc_audio.wav> --shared-too
  ```

## Gate results (2026-12-10, live pace, both streams 10 minutes or more)

| Candidate | Mixed error rate | Public slice | Josh's speech | RTF PC audio | RTF microphone | Worst lag | CPU % | Peak memory |
|---|---|---|---|---|---|---|---|---|
| `x-asr-zh-en-480ms`, two copies | 10.0% | 10.1% | 9.9% | 0.193 | 0.186 | 0.42 s | 19 | 1,537 MB |
| `zipformer-bilingual-zh-en-2023-02-20` | 22.0% | 23.1% | 20.3% | 0.094 | 0.092 | 0.17 s | 15 | 920 MB |
| `sense-voice-small-2024-07-17` | 15.5% | 16.2% | 14.3% | 0.066 | 0.056 | 1.32 s | 3 | 897 MB |
| `x-asr-zh-en-480ms`, shared | 10.0% | 10.1% | 9.9% | 0.171 | 0.167 | 0.11 s | 11 | 914 MB |

Errors over 1,684 tokens: X-ASR 169 (107 on the slice, 62 on Josh's speech),
SenseVoice 261, the bilingual Zipformer 371. Every candidate passes the
speed bar (0.5) and the CPU target (50%). The chosen model's real-time factor
line, as the run printed it:

```text
| x-asr-zh-en-480ms, shared | 10.0% | 10.1% | 9.9% | 0.171 | 0.167 | 0.11 | 11 | 914 |
```

## Decision

- **Model: `x-asr-zh-en-480ms`** (X-ASR-zh-en, streaming, 480 ms chunks).
  RE4's rule: the lowest mixed error rate of the candidates that pass the
  speed bar, lowest on both the public slice and Josh's speech. Approved by
  Josh, 2026-12-10.
- **One loaded model, shared by both streams**, each stream with its own
  sherpa-onnx stream state and thread. Two copies peaked at 1,537 MB, the
  whole app's 1.5 GB limit before the window and translator exist; shared,
  914 MB with identical text and a lower real-time factor, CPU and lag. This
  deviates from CA1's "its own recognizer"; Josh chose it, 2026-12-10. What
  it costs: both streams share one endpoint setting, switching a stream off
  frees no memory, and a backlog on one stream slows the other.
- **Regression baseline:** the public slice decoded alone in 480 ms chunks
  scores 108 errors in 1,057 tokens (10.2%); inside the gate's microphone
  stream it scored 107, because the decoder carries context across
  recordings.
  [`test_chosen_model.py`](../tests/pctest/test_chosen_model.py) fails if
  the chosen model does worse.

## Findings

- **Sharing is safe to run:** a blind second opinion (2026-12-10) picked
  sharing, rated clear, after reading sherpa-onnx's source: decoding writes
  only the stream passed in, and sherpa-onnx's own websocket server shares
  one recognizer across worker threads. A stress test decodes on two threads
  at once, three times, and matches a single stream's text.
- **Candidate 2** dropped "Four score and seven years ago" from the test WAV,
  right after the switch from Chinese; it writes English in capitals, and the
  punctuation model put a Chinese full stop after English text.
- **Candidate 3** gives no partials: each phrase appears only after it ends
  (worst lag 1.32 s), which works against the 1.0 s targets for partial text
  and final lines (Step 3).
- **X-ASR's language guess:** it gives none, which leaves TR3's tie rule
  (equal Chinese characters and English words) to be settled at M4.
  SenseVoice gives one per phrase.
- **RE4 open item:** X-ASR's text-format setting does not change its
  punctuation (settled at M1, 2026-12-09).
- **X-ASR punctuates as it streams (RE4, RE8; measured 2026-12-13):** its
  sentence-end marks appear in its partials, before its line closes, so one
  sentence per line can close pieces early. On the public slice, decoded in
  the app's 480 ms chunks, 20 of its 28 lines held a sentence end in the
  final, and all 20 already showed one in a partial before the line closed;
  the other 8 held none. Of the 69 sentence lines cut from them, 41 closed
  early from a partial and 28 with the engine's final. Counts only; no text
  was printed or kept.
- **Two bugs the gate found, fixed before the final run:**
  - `--record` lost sound when the data folder sat on a USB hard disk: each
    write ran in the thread that reads the device, so a waking or busy disk
    blocked it and the device dropped what it could not hold (0.2 to 4.8 s
    of microphone sound per run; 26 silence-filled gaps, 2.9 s, in the PC
    audio). Writing now has its own thread, and lost microphone sound is
    reported. The PC-audio recording above predates the fix; it is played
    for load only.
  - Loading a whole recording took about 5.2 GB inside the resampler, so
    every candidate's peak memory read 5,672 MB. Long inputs now go through
    in steps.
- **A first gate run (2026-12-10, 12:43) is superseded:** its reference still
  held about 143 tokens the recording never reached, and its memory column
  was the loading spike.
- **Echo guard (CA6):** the microphone file from the PC-audio session is not
  in the data folder, so M3 records PC audio through the speakers again to
  tune the echo guard.

## Echo-guard tuning (M3, 2026-12-10)

CA6's starting values were tuned on one speakers-on recording, 6 minutes of
both sources (`--record 360`, kept outside the repository with the other
PC-test recordings). A talk video played through the laptop's own speakers
at 48% volume; the microphone (Focusrite Input 1) heard it at a peak of
-34 dBFS without speech, and X-ASR transcribed that echo almost as fully as
the PC audio itself (56 units against 55 in a 10 s check). Josh read 12
unmarked lines of the reading script (2-5, 8, 10, 15, 16, 18-21), about half
over the video and half in pauses, and said four short replies (好的, 对, OK,
谢谢).

Method: both files decoded once in alternating 480 ms chunks, as the two
live threads run, and cleaned as the stream worker does; then replayed
through the real coordinator at each setting. A microphone line counts as
Josh's when it matches the script, as the replies when it is made of them,
and as echo otherwise. Counts only.

| Similarity | Window | Echoes dropped | Josh's lines kept | Wrong drops | Replies kept |
|---|---|---|---|---|---|
| 0.5-0.8 | 3, 5 or 8 s | 10 of 10 | 12 of 12 | 0 | yes |
| 0.9 | 3, 5 or 8 s | 9 of 10 | 12 of 12 | 0 | yes |

- Josh's lines all scored under 0.5 similarity to the nearby PC text; the
  echoes scored 0.7 and up, most 0.8 or more. The starting values (0.8,
  5 s, 4 units) sit in the safe range with the widest margin on Josh's side,
  so they are kept unchanged (Settings Contract row 9).
- The four replies were said close together, so the recognizer joined them
  into one 6-unit line with no likeness to the PC text, and it was kept. The
  rule for a short line on its own (under 4 units, dropped only on a
  whole-line match) was not exercised here; the echo-guard table test
  covers it.
- One recording, one room, one video: re-tune if echoes slip through with
  other speakers or a louder room.

### Re-tuned for one sentence per line (2026-12-11)

[One sentence per line](one-sentence-per-line.md) closes shorter lines on
both sources, so the evaluation was run again on the same recording,
through the real coordinator, with each source's lines cut as the app now
cuts them (counts only). Here each microphone line is counted, so the counts
differ from the table above; the PC audio gave 45 lines instead of 15.

| Similarity | Echoes dropped | Josh's lines kept | Wrong drops | Replies kept |
|---|---|---|---|---|
| 0.8 | 30 of 32 | 18 of 18 | 0 | yes |
| 0.7 | 31 of 32 | 18 of 18 | 0 | yes |
| 0.5-0.6 | 32 of 32 | 18 of 18 | 0 | yes |

- The two echoes missed at 0.8 are short lines in which the recognizer
  heard a few words differently (similarity 0.69 and 0.78): in a short line
  each wrong word weighs more. A wider window (8 or 10 s) changed nothing.
- Josh's lines now score up to 0.38 against nearby PC text (0.12 before),
  as a short line matches a few PC words by chance more easily.
- Josh chose 0.6: it drops every echo here and keeps a clear gap above
  Josh's lines. The window (5 s) and the short-line rule (4 units) are
  unchanged (Settings Contract row 9).

## More languages (issue #2, measured 2026-12-20)

**Status: decided by Josh, 2026-12-20: both models below are used, Japanese
marked as less accurate.** A blind second opinion made the same choice. The
plan is in [more-languages-prd.md](more-languages-prd.md), "The PC test".
The two run side by side:

| Key | For | How it decodes | License |
|---|---|---|---|
| `x-asr-zh-en-480ms-int8` ("small X-ASR") | English and Chinese, in place of the default's float32 files | Streaming, 480 ms chunks | Apache-2.0 |
| `nemotron-3.5-asr-streaming-0.6b-560ms` ("new model") | 15 languages, one chosen or detected | Streaming, 560 ms chunks | OpenMDW-1.1 |

### Load: 10 minutes at the live pace, 2 threads, mains power

| PC audio | Microphone | RTF | Worst lag | CPU % | Peak memory | Tokens on screen within 1.2 s |
|---|---|---|---|---|---|---|
| Small X-ASR | Small X-ASR | 0.124 / 0.122 | 0.11 s | 10 | 501 MB | not measured in this run |
| New model (Japanese) | New model (Korean) | 0.419 / 0.408 | 0.62 s | 28 | 904 MB | 99.7% / 99.8% |
| New model (Japanese) | Small X-ASR | 0.392 / 0.123 | 0.49 s | 23 | 1,104 MB | 100% / 100% |
| *Limit* | | *0.5* | | *50* | *1,536 MB* | *90%* |

Every limit that was measured is met, with these bounds:

- **The second row holds only with the half-step gap** between the two
  sources (below). Without it, 30-second runs gave a real-time factor of
  0.49 to 0.61, over the limit. The app has the gap since 2026-12-21, and
  the run is repeated in it below.
- The window and the translator are not in these numbers; Python and the
  loaded test audio are. The whole app is measured when it is built.
- Delays count the model's tokens (parts of words), not whole words as
  Step 3 does.
- The new model was read from the internal drive, where it loads in 4 s;
  from the data folder's slow USB drive it took 136 s. Loading is not part
  of the runs.

### The same load in the app (2026-12-21)

The new model on both sources for 10 minutes, through the app's own speech
models, session and streams, the files read from the data folder. The window
and the translator are still not in these numbers. Delays count the words of
the finished lines here, as Step 3 does, a Japanese or Korean character being
one.

| Run | RTF (Japanese / Korean) | CPU % | Peak memory | Words on screen within 1.2 s | Notices |
|---|---|---|---|---|---|
| 1 | 0.464 / 0.457 | 31 | 1,013 MB | 99.1% / 98.5% | The microphone fell behind once and caught up |
| 2 | 0.409 / 0.415 | 29 | 1,002 MB | 99.7% / 99.8% | None |
| *Limit* | *0.5* | *50* | *1,536 MB* | *90%* | |

- **Both runs are inside every limit, but the first only just:** its
  real-time factor was 0.04 under it. What slowed it is not known; the tool
  did not yet record slow steps. Small file searches ran on the PC during
  its first minutes. Run 2 had the PC to itself.
- **Run 2 had 16 steps** in about 2,100 that took longer than the 0.56 s of
  sound they were given (the longest 0.75 s). No other program was busy at
  those moments; each stream made up for them within its next steps.
- **Changing the language works with the real models:** in a 75-second
  session PC audio went from English and Chinese to Japanese, then to French,
  while the microphone went on. The open line closed with its last words;
  Japanese was heard 8 s later, after its model had loaded; French at once,
  as the model was there.

### Accuracy

English and Chinese, same recordings as the gate run (1,684 tokens):

| Model | Errors | Public slice | Josh's speech |
|---|---|---|---|
| `x-asr-zh-en-480ms` (default) | 169 (10.0%) | 107 | 62 |
| `x-asr-zh-en-480ms-int8` | 162 (9.6%) | 106 | 56 |

This is a tie: 0.4 points apart. RE4 reads "The default wins a tie within 1
point", which would keep the default. Beside the new model, though, the
default takes 1,496 MB (a 2-minute run) without the window and the
translator, against Step 3's 1.5 GB for the whole app. Josh let the memory
limit come first; the change to RE4 is
[proposed](instruction-file-proposals-2026-12-20.md), and issue #2 is not
merged before it.

The public slice decoded alone scores 103 errors in 1,057 tokens (9.7%) with
the small X-ASR (measured 2026-12-21, against the big one's 108).
[`test_chosen_model.py`](../tests/pctest/test_chosen_model.py) checks that
number now.

The new model on the first 40 sentences of FLEURS' test split per language
(Japanese and Korean count per character, French and English per word; first
words: the first 4 characters or 2 words after a pause):

| Language | Errors, chosen | Errors, detected | First words, chosen | Sentences with an end mark |
|---|---|---|---|---|
| Japanese | **16.3%** | 17.0% | **75%** (120 of 160) | 32 of 40 |
| Korean | 10.0% | 10.9% | 89% (142 of 160) | 40 of 40 |
| French | 13.3% | 13.3% | 81% (65 of 80) | 17 of 40 |
| English | 12.9% | 13.5% | 80% (64 of 80) | 36 of 40 |
| *Target (Japanese, Korean, French)* | *15%* | | *80%* | |

- **Japanese misses both targets as scored.** Part of it is spelling: the
  model writes numbers as words (七十八 for 78). With numbers written alike
  on both sides, Japanese has 12.5% errors, inside its target, and 78% of
  first words, still under 80%. (A one-time script did this; the tool
  instead gives each score again without the sentences that hold digits.)
  Only Japanese was scored this way; the other languages' references hold
  digits too, so their errors are counted on the strict side.
- **Other Japanese errors** include words of the same or a close sound
  written with other characters (地殻 "crust" as 近く "near"); not counted.
- **French passes the first-words target by one word** (64 of 80 is 80%).
- **French often ends without a full stop.** Such a line still closes after
  the 1.2 s pause; within unbroken speech, one line can hold two sentences.

### What was tried

| Change | Result | Kept |
|---|---|---|
| First step 110 ms longer, the extra sound the new model waits for (`lead_seconds`) | Words on screen within 1.2 s: 58% before, 100% after (runs of under a minute) | Yes |
| The second source starts half a step later, so two sources on the new model do not work at the same moment | RTF 0.49-0.61 before, 0.34-0.36 after (30 s runs, twice each). So far in the measuring tool only; the app must do the same | Yes |
| Quiet noise instead of pure silence between sentences | Japanese, 10 sentences: first words 26 of 40, against 27; errors 22.2%, against 10.6% | No |
| The model's memory kept across a pause | Japanese, 10 sentences: 26 of 40, against 27 | No |
| A fresh start with the last second before the speech | 40 sentences: Japanese first words 124 of 160, against 120, but more errors in Japanese, Korean and French (by 0.7, 1.4 and 1.3 points) | No |
| A stronger push to write (`blank_penalty` 3 instead of 2) | End marks in French 37 of 40, against 17, but more errors in all four languages (by 1.0 to 2.8 points), French at 16.1% | No |

At both settings the new model wrote nothing in 20 s each of silence, three
levels of noise, and tones.

### What this test does not show

- **Real videos and talk.** The sentences are clean, read aloud, and 2.5 s
  apart: no conversation, music, or fast speech.
- **The other 11 languages** of the new model were not scored here. By its
  maker's own figures ([more-languages.md](more-languages.md)), Ukrainian
  (15.6%) is worse than Japanese (12.4%).
- **`blank_penalty` 2 was chosen on sentences that are also scored here**, so
  these results may flatter it a little.
- The runs' raw output was not kept, only these figures.

### Commands

```sh
python -m realtime_subtitles.pctest --one x-asr-zh-en-480ms-int8 --shared --minutes 10 --own-speech <voice.wav> --own-reference <reading-script.md> --pc-audio <pc_audio.wav> --json <result.json>
python tools/measure_languages.py load --pc ja --mic ko --minutes 10
python tools/measure_languages.py load --pc ja --mic en_zh --minutes 10
python tools/measure_languages.py accuracy ja ko fr en --clips 40 [--detect]
```

The second tool was given `--models <folder>` before the subcommand, a copy
of both models on the internal drive.

## Re-reading trial (2026-12-21 to 12-25)

**Why:** after the in-app run, Josh played a Japanese, a Korean and a French
film and found the text wrong and sometimes standing still. A trial looked
for a better way, with scripts outside the app, one stream at a time, on
this laptop. Josh chose re-reading on 2026-12-25 (PRD F5).

**Re-reading:** a whole-sentence model reads the phrase still being spoken
again every 0.7 s (Parakeet: every 1 s), at most 8-9 s long; a line closes
when two readings agree on its sentence, at a pause, or at the longest gap
between words in a long phrase.

**Errors on the first 40 FLEURS test sentences of each language**

| Language | Nemotron (streaming) | Whole-sentence model |
|---|---|---|
| Japanese | 16.3% | 8.4% (SenseVoice-Small) |
| Korean | 10.0% | 7.9% (SenseVoice-Small) |
| French | 13.3% | 5.5% (Parakeet TDT 0.6B v3) |

**Speed and memory, one stream:** computing 0.46 (Japanese), 0.37 (Korean)
and 0.44 (French) s for each second of sound; one reading took 0.38, 0.23
and 0.40 s (median); the script's memory 376-380, 412-659 and 868 MB. Both
streams for 10 minutes, in the app, are still to be measured (RE4).

**Josh's films, 2 1/2 minutes each, replayed at live pace**

| | Speech with no new text for over 2 s (today / re-reading) | Shown characters that change later (re-reading) |
|---|---|---|
| Japanese | 2.9 s / 0 s | 16% |
| Korean | 15.5 s / 2.5 s | 22% |
| French | 18.0 s / 5.0 s | 16% |

Today's app changes no character it has shown. Josh judged the two sides
blind, named A and B.

**Three songs, against their published lyrics** (lyrics never stored)

| Song | Lyrics heard right (today / re-reading) | Error rate (today / re-reading) |
|---|---|---|
| Japanese | 48% / 52% | 54% / 49% |
| Korean | 25% / 75% | 75% / 26% |
| French | 73% / 70% | 39% / 31% |

The French song first lost most of its words: the voice detector, fed sound
whose loudness boost followed each 0.224 s piece, heard voice in 17% of it
(83% at a fixed boost). With a boost that changes slowly it heard 63%, and
the row above was measured. Parakeet alone, reading plain 8-20 s pieces,
heard 86-91% of the lyrics. A Japanese word written in kana where the
lyrics use kanji counts as an error.

## Step 5: re-reading in the app (2026-12-25)

Measured with `tools/measure_languages.py`, through the app's own engine.
The table in "Re-reading trial" gave each model whole sentences; the app
reads speech while it goes on, and first did much worse.

**Lost words, found and fixed.** The voice detector missed quiet speech after
louder speech, because the loudness boost took about 26 minutes to forget
half of a loud sound: in a check of 16 sentences, 60 of 61 lost Japanese
characters and 28 of 39 lost English words were never read at all. The
detector now has its own boost, which follows a speaker within seconds, and a
threshold of 0.3 (0.5 before). Parakeet also left words out without silence
around a reading, so its readings get 0.3 s on both sides; SenseVoice heard
songs worse with it and gets none.

Errors, 40 FLEURS sentences a language:

| Language | Before | After | Nemotron, told the language |
|---|---|---|---|
| Japanese | 16.4% | 9.9% | 16.3% |
| Korean | 12.1% | 7.7% | 10.0% |
| French | 10.5% | 7.2% | 13.3% |
| English alone | 23.2% | 10.5% | 12.9% |

Lyrics heard right, readings at fixed times: Japanese 60.2% before, 59.8%
after; Korean 76.4%, 78.3%; French 87.3%, 90.4%.

**Speed: the real-time bar passes, the delay does not.** Sentences 0.3 s apart, no window and no translation.
RTF is the real-time factor (limit 0.5 per stream); "in time" is the share of
words shown within 1.2 s (target 90%).

| Run | RTF | In time | CPU | Peak memory | Fell behind |
|---|---|---|---|---|---|
| French + English/Chinese, 10 min, before the fix | 0.39 / 0.12 | 41% / 100% | 21% | 1,386 MB | never |
| French + Japanese, 10 min, before the fix | 0.59 / 0.46 | 17% / 36% | 29% | 1,529 MB | 4 times |
| The same, repeated | 0.45 / 0.34 | 32% / 58% | 23% | 1,532 MB | 5 times |
| French + English/Chinese, 10 min, after, PC slowed | 0.76 / 0.29 | 3% / 100% | 47% | 1,408 MB | over 40 times |
| French + Japanese, 10 min, after, PC slowed | 0.78 / 0.67 | 2% / 13% | 41% | 1,542 MB | over 40 times |
| **French + English/Chinese, 10 min, after, full speed** | 0.40 / 0.10 | 54% / 100% | 21% | 1,391 MB | never |
| **French + Japanese, 10 min, after, full speed** | 0.42 / 0.32 | 51% / 72% | 22% | 1,524 MB | never |
| Japanese + English/Chinese, 1 min, after, full speed | 0.37 / 0.11 | 68% / 100% | 19% | 768 MB | never |
| Korean + English/Chinese, 1 min, after, full speed | 0.26 / 0.12 | 70% / 99% | 16% | 755 MB | never |

At full speed 90% of words were shown within 1.8-1.9 s (French), 1.4-1.5 s
(Japanese) and 1.5 s (Korean).

- **The PC slowed down, not the app:** old and new settings in turn, a minute
  each, gave French 0.80, 0.77, 0.77, 0.78 (old, new, new, old). The
  processor ran at 47-111% of its base speed then, 127-178% during the
  repeat, with Windows' performance limit at 89%. Josh found the screen had turned off;
  with it kept on, the full-speed runs held a median of 172-178%.
- **The delay misses its target at full speed too.** Before the fix, one
  minute each: Japanese 76%, Korean 77%, French 43% in time. Reading more
  often did not help: French every 0.5 s gave 24% and an RTF of 0.66.
- **Japanese and Korean every 0.67 s** (three pieces of 0.224 s; 0.7 s was
  really four, 0.896 s): 84% and 88% in time, against 74% and 79% (a minute
  each). Errors 9.4% and 7.5%, against 9.9% and 7.7%. The songs were not
  scored again.

**The whole app: window and translation on** (2026-12-25, 10 minutes each,
English/Chinese on the microphone, `load --whole-app`). A line's limit is
2.5 s from its last word when it closes while someone speaks; when a pause
closes it, that pause (0.6 s here) and 1.2 s.

| PC audio | RTF | Words within 1.2 s, 90% within | Lines in time | Closed while spoken: in time, median | Closed by a pause: in time, median | Translations within 1.5 s | Peak memory |
|---|---|---|---|---|---|---|---|
| French, re-read | 0.45 | 48%, 1.95 s | 48% | 4%, 3.9 s | 69%, 1.6 s | 100% | 1,543 MB |
| Japanese, re-read | 0.41 | 85%, 1.27 s | 45% | 25%, 3.8 s | 64%, 1.5 s | 99.5% | 997 MB |
| Korean, re-read | 0.33 | 88%, 1.22 s | 69% | 17%, 4.2 s | 86%, 1.5 s | 97.7% | 945 MB |
| French, Nemotron | 0.38 | 100%, 0.90 s | 100% | 100%, 0.7 s (all its lines, against 2.5 s) | not told apart | 99.5% | 1,353 MB |

- **Not passed: finished lines of every re-read language, and French's
  memory** (limit 1,536 MB; the tool's own recordings are in the number).
  French with Japanese took 1,603 MB in a one-minute run. Nothing fell behind.
- Lines not timed, being sentences cut out of a longer line: French 23,
  Japanese 12, Korean 2. Nemotron's words are counted by its tokens.
- **Why lines were late:** past 9 s with no sentence end, the phrase was cut
  at its longest gap, often seconds old. A pause waited for one more reading
  of the whole phrase, and noise after the last word kept a line open.

**Lines closed sooner** (2026-12-25, the same 10-minute runs). A long phrase
is now cut at a recent gap, and never inside a word; Parakeet's from 7 s,
not 9. A line also closes once no new word has come for 1.2 s, and a pause
needs no new reading when the last one heard all but that quiet.

| PC audio | RTF | Words within 1.2 s, 90% within | Lines in time | Closed while spoken: in time, median | Closed by a pause: in time, median | Translations within 1.5 s | Peak memory |
|---|---|---|---|---|---|---|---|
| French | 0.33 | 51%, 1.87 s | **96%** | 90%, 2.1 s | 100%, 1.2 s | 94.8% | 1,537 MB |
| Japanese | 0.32 | 88%, 1.23 s | **92%** | 95%, 1.9 s | 87%, 1.2 s | 99.5% | 949 MB |
| Korean | 0.26 | 89%, 1.22 s | **94%** | 82%, 1.9 s | 98%, 1.3 s | 100% | 947 MB |

- **Finished lines pass (target 90%).** Lines not timed: French 22, Japanese
  17, Korean 1. An earlier set of runs is not used: the tool left out lines
  that closed with no new reading.
- **French's memory** holds about 73 MB of the test's own sound (two sources,
  600 s at 16,000 samples a second, 4 bytes each), which the app never has:
  about 1,464 MB without it, by calculation. The tool has since played its
  sound from disk.
- **What it costs:** errors on the same 40 sentences, Japanese 11.1% (9.4%
  before), Korean 7.3% (7.5%), French 9.0% (7.2%). Lyrics heard right:
  Japanese 60.8% (59.8%), Korean 73.4% (78.3%), French 85.8% (90.4%), though
  these ran at the PC's own pace and the earlier ones at fixed times. A
  shorter phrase gives the model less to go by.

**Two sources on two large models** (2026-12-25, 10 minutes each, window and
translation on, the test's sound played from disk, so the memory is the app's
own). French is on the PC audio. The limits are 1,536 MB, 90% of lines in time,
and 90% of words within 2.0 s (French) and 1.5 s (Japanese).

| Microphone | Peak memory | Lines in time: French, other | 90% of words within: French, other | RTF: French, other | CPU |
|---|---|---|---|---|---|
| English/Chinese (X-ASR) | 1,442 MB | 97%, streamed | 1.96 s, 1.03 s | 0.34, 0.12 | 21% |
| Japanese (SenseVoice), first run | **1,563 MB** | **73%**, **84%** | **2.45 s**, **1.59 s** | 0.40, 0.37 | 23% |
| Japanese, second run | 1,526 MB | 90%, **85%** | 1.92 s, 1.29 s | 0.35, 0.32 | 21% |
| English alone (Nemotron) | **1,917 MB** | **88%**, streamed | 1.99 s, 0.91 s | 0.36, 0.39 | 27% |

Japanese on the PC audio with English alone on the microphone passes: 1,390 MB,
93% of lines in time, 90% of words within 1.38 s, RTF 0.34 and 0.39, CPU 26%.
Only a language Parakeet hears, beside another large model, misses a limit.

- Bold misses its limit. Nothing fell behind in any run. The lines of a model
  that streams are not timed by this tool.
- **The lighter way** (both on Nemotron, PRD F16), French with Japanese:
  1,080 MB, 100% and 94% of lines within 2.5 s, 90% of words within 0.94 s and
  0.92 s, RTF 0.42 and 0.43, CPU 31%. Every target passes. Switching either way
  took 3 to 8 s a source. No PC with 8 GB was tested.
- **Nothing cheap saves memory or time:** reading 9.5 s of silence once after
  loading, readings of a few fixed lengths, letting the two models take turns
  (Japanese lines then came later), and three threads for Japanese.
- **Unloading works:** with French and Japanese loaded, then English/Chinese in
  French's place, memory fell from 1,242 to 660 MB (no window). A model loads
  again in 3 to 9 s from the internal disk, its file check included.

### A Korean film (2026-12-25)

Josh's 21 minutes, replayed through the app's engine; no true text to score.

| SenseVoice | Lines | With no Korean | Korean letters |
|---|---|---|---|
| Told no language | 300 | 191 | 1,699 |
| Told Korean | 199 | 11 | 1,889 |
| ... and no lone syllable without a voice | 166 | 7 | 1,853 |

FLEURS, told: Japanese 10.1% errors (11.1% before), Korean 8.3% (7.3%).
Songs heard right: 60.3% and 72.6% (60.8%, 73.4%).
`set_config` cannot change a loaded model's language: 0 of 16 readings then
matched those of a model loaded with it.

**Japanese + Korean together, whole app, 10 min** (2026-12-26, full speed):
words 90% within 1.38 s and 1.31 s (target 1.5 s), lines in time 94.6% and
**88.5% (54 of 61; target 90%: missed, accepted by Josh)**, 998 MB, RTF 0.34 and 0.28.

## Earlier runs (superseded by the gate run)

### Preliminary (2026-12-10, fast, public slice only)

| Candidate | Mixed error rate | RTF PC audio | RTF microphone | CPU % (fast) | Peak memory |
|---|---|---|---|---|---|
| `x-asr-zh-en-480ms` | 10.2% | 0.260 | 0.259 | 90 | 1,423 MB |
| `zipformer-bilingual-zh-en-2023-02-20` | 24.8% | 0.109 | 0.109 | 90 | 806 MB |
| `sense-voice-small-2024-07-17` | 15.9% | 0.076 | 0.076 | 48 | 780 MB |

Each stream played the 367.6 s slice once. Both streams recognize the same
slice here, so the error rate counts it twice.

### Live-pace rehearsal (2026-12-10, X-ASR, public slice only)

The default model at the live pace, two copies against one copy shared by
both streams (`--shared-too`), one pass of the slice per stream (6.1 min):

| Run | Mixed error rate | RTF PC audio | RTF microphone | Worst lag | CPU % | Peak memory |
|---|---|---|---|---|---|---|
| `x-asr-zh-en-480ms`, two copies | 10.2% | 0.185 | 0.188 | 0.16 s | 20 | 1,423 MB |
| `x-asr-zh-en-480ms`, shared | 10.2% | 0.167 | 0.167 | 0.15 s | 11 | 801 MB |

Both pass the speed bar (0.5) and the CPU target (50%).
