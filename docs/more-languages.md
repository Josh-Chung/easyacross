# More languages: understand speech beyond English and Chinese

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`) for GitHub issue #2, started
2026-12-20. A language beyond the pair was left out of version 1 (B6), so
this is its own task.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-20.**

### The need

Issue #2 (Josh): "There are many videos speaking other languages. And I
cannot understand them more than English and Chinese." The idea: set a
target language, and let the recognition model tell which language it
hears, if a model can.

What the code has today: one recognition model, X-ASR, which knows only
English and Chinese, and a fixed pair: English is translated into Chinese
and Chinese into English. The translators already know far more languages.

Josh's choices (2026-12-20):

- **Languages to test first:** English, Japanese, Korean, French, and
  Chinese (into English, for learning).
- **Who:** anyone, with any first language, because the repository is
  public.
- **Translated into:** a setting. It starts as Windows' own language, and
  the user can change it.
- **Where it is changed:** also on the subtitle window and on the lookup
  popup.
- **The spoken language** can be chosen on the subtitle window too.

### Requirements

1. **Your language.** Speech in any other language is translated into it.
   It can be any language Microsoft Translator translates into. It follows
   Windows' display language until the user picks one.
2. **Your second language.** Speech in your own language is translated into
   this one, or not at all (Off). With Chinese as your language and English
   as the second, English and Chinese work as they do today.
3. **The spoken language, for each source.** PC audio and the microphone
   each have one of:
   - **English and Chinese:** today's model, including both inside one
     sentence;
   - **Detect automatically:** the new model tells the language itself;
   - **one language,** which is a little more accurate than detecting it.
4. **A language button on the subtitle window,** beside Start, Stop, PC and
   Mic. It opens a menu with the spoken language of each source and the
   language to translate into.
5. **The language to translate into on the lookup popup.** Changing it
   translates the text in the popup again at once.
6. **One setting everywhere.** The subtitle window, the popup and Settings
   always show the same choice, and a change in one shows in the others.
   Settings also holds the second language.
7. **A change applies without a restart,** also during a session: from the
   next line on. Lines already shown stay as they are. While a model loads,
   the window says so, and the other source keeps going.
8. **The new model is downloaded only when it is needed:** the first time a
   spoken language needs it. The app gives the size (682 MB) and asks first,
   then shows the progress. Every file is checked as today's are (RE5).
   Someone who stays with English and Chinese never downloads it.
9. **Lookups in any language.** Selected text is translated into your
   language; text already in your language goes into your second language.
   With the second language off, the popup says the text is already in your
   language, and nothing is translated.
10. **English and Chinese get no worse:** as accurate and as fast as now.
11. **The other features keep working:** one sentence per line, the echo
    guard and saved files work in every spoken language. The cleanup of
    repeats and fillers stays with English and Chinese, whose word lists it
    has; other languages are shown as recognized.
12. **Every script is readable** in the subtitle window, the popup, the
    history and saved files. Languages written from right to left, such as
    Arabic, are shown that way.
13. **Paid translators follow the same two languages.** Nothing switches to
    a paid provider by itself (B2).
14. **Test my PC** also measures the new model once it is downloaded, and
    says which choices this PC is fast enough for.
15. **Every new word of the interface** is in English, Simplified and
    Traditional Chinese (issue #5).

### Who and where

Anyone with a Windows PC like Josh's laptop (Intel Core i7-8550U, 16 GB of
memory) or faster.

### Success criteria

- A Japanese, a Korean and a French video each show subtitles as people
  speak, with a translation in the chosen language.
- The PC test passes for 10 minutes with both sources on: at most 0.5 s of
  computing for each second of audio, at most 50% CPU and 1.5 GB of memory,
  for the whole app. This holds with both sources on the new model, and with
  one source on each model.
- On fixed public recordings, with the language chosen: at most 15% errors
  for Japanese, Korean and French; on the project's Chinese-English slice,
  no more than today's 108 errors in 1,057.
- **First words:** at least 80% right in the first words after a pause, for
  Japanese, Korean and French. If this cannot be reached, Josh sees the
  numbers and decides before anything is merged.
- 90% of translations appear within 1.5 s, as today.

### Checked by tests in seconds (gate item 5)

- For fixed combinations of the spoken language, your language and your
  second language, the right target language is chosen, or none.
- Your language follows Windows until it is chosen: Japanese Windows gives
  Japanese, Taiwan's gives Traditional Chinese, and a language the
  translator lacks gives English.
- A change in the subtitle window, the popup or Settings shows in the other
  two and is saved.
- Changing the language in the popup sends the same text once more, with
  the new target, and a private part hidden before stays hidden (B1).
- The new model is not downloaded or loaded while both sources are set to
  English and Chinese.
- Against a stub translator: the request carries the text and its languages
  and nothing else.
- The new words show no English in either Chinese interface, and every
  label fits (issue #5's tests).

### Open points (Claude's defaults; change any at review)

1. **15 spoken languages are offered:** English, Spanish, French, Italian,
   Portuguese, Dutch, German, Turkish, Russian, Arabic, Hindi, Japanese,
   Korean, Vietnamese and Ukrainian, with Chinese through "English and
   Chinese". The new model's maker reports 18-30% errors for 12 more, such
   as Polish and Swedish, and says 8 others need more training first. They
   are left out until a model is good at them.
2. **The spoken language at first:** "English and Chinese" for both sources
   when Windows is in English or Chinese; "Detect automatically" otherwise.
3. **The second language at first:** English; Off when your language is
   English. It changes along with your language until the user picks one.
   So with Windows in English, English speech gets no translation until the
   user picks another language.
4. **The small version of today's model replaces the big one** (134 MB
   instead of 615 MB), because the two models only fit in memory together
   that way. It made 103 errors where the big one made 108. A new model is
   Josh's decision after the full PC test (RE4).
5. **The app chooses no model by itself.** Going from an English video to a
   Japanese one means choosing the spoken language. One exception (Josh,
   2026-12-25): two languages that need two large models share a lighter one
   on a PC with 8 GB of memory or less, unless the user chooses otherwise.
6. **A model stays loaded while a source's last choice needs it,** also when
   you stop and start; one that neither source needs is unloaded, so changing
   back to its language loads it again (Josh, 2026-12-25; until then every
   model stayed until the app quit, which took too much memory).
7. **The tray menu gets no language choice.** Settings, one click away from
   it, has them all, also while the subtitle window is locked.

### Out of scope

- **The app's menus in more languages:** English, Simplified and Traditional
  Chinese stay.
- **Switching between the two models by itself,** by listening for the
  language first.
- **Several languages inside one sentence,** other than English and Chinese.
- **Cantonese, Thai, Indonesian** and other languages the new model does not
  know or does not know well.
- **Using the PC's graphics chip** to run the model faster (B6).

### Boundaries and rules

No boundary (B1-B6) is crossed. Recognition stays on the PC, and only final
subtitle text and picked text go to the translator. The languages, their
defaults and the menus are details this document decides, so the
instruction files need no change.

## What was measured before this was written (2026-12-20)

On Josh's laptop, mains power, the app closed, sherpa-onnx 2.0.4. These are
short runs to see whether the idea can work. The full PC test (RE4) still
decides.

### The new model

| | |
|---|---|
| Model | NVIDIA Nemotron 3.5 ASR Streaming 0.6B, revision `ea30d66` of 2026-09-10 (https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b) |
| Files tested | sherpa-onnx's int8 conversion with 560 ms chunks, revision `ab43d89` (https://huggingface.co/csukuangfj2/sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-560ms-int8-2026-06-11), 682 MB; the three model files match their published checksums |
| License | OpenMDW-1.1 (https://openmdw.ai/license/1-1/, read 2026-12-20): free to use and pass on, with the license and notices kept |
| Languages | 19 locales in 15 languages ready to use, 13 locales less accurate, 8 that need more training |

Its maker's error rates with the language detected, 560 ms chunks, on the
FLEURS test set: Spanish 4.3, Italian 4.5, Portuguese 5.6, Korean 7.5,
German 8.6, English 8.8, Hindi 9.3, French 9.5, Russian 10.6, Turkish 11.5,
Vietnamese 12.0, Arabic 12.2, Dutch 12.2, Japanese 12.4, Ukrainian 15.6, and
**Mandarin 20.4** (characters for Korean, Japanese and Mandarin, words
otherwise). Chinese therefore stays with X-ASR.

### Speed and memory

One minute at the live pace, 2 threads, one loaded copy of each model.
Memory is the models and Python, without the app's window.

| PC audio | Microphone | Computing per second of audio | 90% of chunks done within | CPU | Memory |
|---|---|---|---|---|---|
| New model | Small X-ASR | 0.39 s and 0.13 s | 0.26 s | 22% | 1,067 MB |
| New model | New model | 0.47 s and 0.47 s | 0.30 s | 23% | 877 MB |
| New model | off | 0.40 s | 0.27 s | 14% | 825 MB |

- Four threads were slower (0.52 s, 62% CPU).
- With the big X-ASR the two models reached 1,497 MB in a 12-second run.
- Loading the new model took 13 to 140 s from Josh's external drive, which
  read 5-7 MB a second; the short times came right after another run.

### Accuracy

Public recordings from FLEURS (CC BY 4.0, revision `70bb2e8`,
https://huggingface.co/datasets/google/fleurs), each language's first
sentences. Punctuation and letter case do not count. The samples are small,
so a few points either way mean little.

Nine to 13 sentences a language:

| | Japanese | Korean | French | English | Chinese |
|---|---|---|---|---|---|
| Language chosen | 11.1% | 10.0% | 14.3% | 12.9% | 27.9% |
| Detected | 11.1% | 10.8% | 14.7% | 12.5% | 24.4% |
| Detected, a new language each sentence | 16.1% | 13.2% | 13.3% | 15.6% | 28.1% |

Six sentences a language, one language at a time, 2.5 s of silence between
sentences. "First words" are the first 4 characters in Japanese and Korean
and the first 2 words in French:

| Blank penalty | Language | Japanese | Korean | French | First words wrong | Sentences with an end mark |
|---|---|---|---|---|---|---|
| 0 (default) | Detected | 19.7% | 6.7% | 15.6% | 23 of 60 | 7 of 18 |
| 0 (default) | Chosen | 12.6% | 6.7% | 14.3% | 19 of 60 | 7 of 18 |
| 2 | Detected | 11.3% | 10.3% | 13.6% | 22 of 60 | 16 of 18 |
| 2 | Chosen | 9.7% | 8.5% | 12.3% | 17 of 60 | 17 of 18 |

- **The blank penalty** is a sherpa-onnx setting that makes the model less
  likely to write nothing. At 2, a value another user reported
  (https://github.com/k2-fsa/sherpa-onnx/issues/4300), it brings the end
  marks that one sentence per line needs.
- **End marks appear while people speak:** all 6 that the model wrote in a
  separate 45-second run per language showed in a partial before the line
  closed, and no partial changed text already written.
- **The first words after a pause** are the weak spot, above all in
  Japanese (10 of 24 wrong at best). A new recognizer stream after each
  pause, with or without silence before it, made it worse.
- **The small X-ASR** (sherpa-onnx's int8 conversion of 2026-06-05, 480 ms
  chunks, with punctuation) made 103 errors in 1,057 on the project's slice
  through the app's own engine; the big one's recorded score is 108.

### Translation

- Microsoft Translator translates into 156 languages, 11 of them written
  from right to left (its languages method, read 2026-12-20).
- It detects the language of a text when none is given, and names it in its
  reply (its translate page, read 2026-12-20). sherpa-onnx does not pass on
  the language the recognizer detected (issue 4300 above, closed).

### Looked at and left out

- **Cohere Transcribe 2 Nano** (Apache-2.0, 14 languages): its maker reports
  fewer errors, but it does not stream, so text would appear only after each
  phrase.
- **Parakeet TDT 0.6B v3** (CC BY 4.0): European languages only, so no
  Japanese or Korean, and it does not stream in sherpa-onnx.
