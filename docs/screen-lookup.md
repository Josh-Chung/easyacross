# Screen lookup: look up text you cannot select

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Issue #7
asked for it, and [selection-translation.md](selection-translation.md) left it
for later. OCR (optical character recognition) is reading text from a picture.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-29.**

### The need

A lookup needs text that can be selected. Three places Josh reads in do not
give it: Kindle, which copies only with its own button; VS Code, where the
app may not press Ctrl+C; and pictures in chats.

Josh's choices (2026-12-29):

- **Used most for** Kindle, VS Code and images in chats.
- **The hotkey is Ctrl+Alt+R** ("read the screen").
- **Translate at once, and an Edit button** to correct what was misread and
  translate it again.

### Requirements

1. **A second lookup hotkey.** Press it and the screen dims; drag a box around
   the text, and let go. It works with or without a session, and is changed in
   Settings beside the others (DI4). A tray menu item does the same.
2. **Esc, a right-click or a click without dragging cancels.** Nothing is read
   and nothing is sent.
3. **The box works on every screen,** at every Windows display scale, and on
   the picture as it was when the hotkey was pressed, so a moving video can be
   read.
4. **Then it is a lookup like any other:** the same popup with the same
   translator, quota, language list, privacy check, length question, speaker
   buttons, history and Save lookups switch.
5. **The text is put together as it was meant:** lines that only wrapped are
   joined into sentences, no space between Chinese characters, one between
   English words. Code keeps its lines.
6. **Edit.** The popup of a screen lookup has an Edit button. It opens the text
   for correction, and Translate sends the corrected text, after the privacy
   check again. The keyboard is enough for all of it. The corrected lookup is
   a new entry in the history, and in the file while saving is on.
7. **No text found:** the popup says so, and nothing is sent.
8. **A program that hides its window from screen capture** gives an empty
   picture. The popup then says that no text was found and that some programs
   do this. The app never works around it.
9. **The picture stays on the PC, in memory only,** and is let go once it is
   read. It is never saved, logged or sent. Only the text goes to the
   translator (B1).
10. **The clipboard is not touched.**
11. **English and Chinese,** both in one box too.
12. **Every new word of the interface** is in English, Simplified and
    Traditional Chinese, with names for screen readers.

### What a first trial showed (Josh's PC, 2026-12-29)

Drawn samples in the look of each use, enlarged twice; characters right, spaces
not counted. Real pages come in the PRD's trial.

| Sample | Windows' own reader, the better of its two languages | RapidOCR 3.10.1, its default models |
|---|---|---|
| Book, English and Chinese | 100% | 100% |
| Chat, English | 100% | 99% |
| Chat, Chinese with English | 95% | 100% |
| Code, English | 92% | 97% |
| Code with Chinese comments | 76% | 100% |
| Time for one sample | under 0.1 s | 1.6 to 2.9 s |
| Added to the app | nothing (a small binding) | models of 32 MB, and libraries |

So neither meets every success criterion as it is: Windows misses mixed text
and code, RapidOCR misses the 1 second. The PRD's trial tries smaller models
and settings of the second, and both together.

Kindle for PC, its window open, does not hide itself from screen capture; a
page of a protected book is still to be checked.

### Who and where

Everyone who uses lookups, on every PC the app runs on.

### Success criteria

- **The text is right:** at least 98 of 100 characters in a Kindle page and in
  a chat picture of ordinary size, and 95 of 100 in VS Code, English and
  Chinese. Measured on samples whose text is known.
- **It is quick:** the text shows within 1 second of letting go, for a box of
  up to a paragraph, on Josh's PC. Its translation follows as for any lookup.
- Checked by tests in seconds: cancelling sends nothing; a box on a second
  screen and at 100, 150 and 200% scale reads the right place; a test card
  number in the picture is held back; corrected text is checked and sent once;
  no picture and no text reaches the disk with saving off.
- **By Josh:** one real lookup each in Kindle, VS Code and a chat picture.

### Open points (Claude's defaults; change any at review)

1. **Which reader is chosen by measurement,** in the PRD: Windows' own, which
   needs no download, or a small free model that also stays on the PC.
2. **Edit is only on screen lookups.** Selected text has no reading mistakes.
3. **The dimmed screen is a still picture** until the box is drawn. Sound and
   subtitles go on behind it.
4. **One box, one lookup.** Text in columns or tables is read line by line.

### Left out

- Translating a picture in place, over the original.
- Reading an area again and again, such as the subtitles inside a video.
- Handwriting, vertical text, and languages beyond English and Chinese.

### Boundaries and targets

- **B1:** touched, not widened. Dragging the box is the deliberate action that
  makes this "picked text"; the picture itself never leaves the PC and is
  never saved.
- **B5:** if a model is added, its license is recorded first.
- Targets changed: none. Speech recognition does not change, so no PC test.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-29,** accuracy checked as each kind's average.

In short: Ctrl+Alt+R freezes the screen; a box is dragged; two small models on
the PC read the text in it; from there it is an ordinary lookup, with Edit.

### What was measured (Josh's PC, 2026-12-29)

Drawn samples with known text; spaces not counted, and wide and narrow marks
counted as the same. RT is RapidOCR's own program; "direct" runs the same models
with the app's own code.

| Reader | 24 samples (book, code, chat; light, dark, 150%) | Slowest |
|---|---|---|
| Windows' own | not run on these; 76% on code with Chinese comments (the URD's trial) | 0.1 s |
| PP-OCRv6 tiny finder and tiny reader, direct | 98.6% | 0.09 s |
| **PP-OCRv6 tiny finder and small reader, direct** | **99.4%** | **0.21 s** |
| PP-OCRv5 mobile, both (RT) | about 99% | 0.92 s |

| Running text, letters only | Tiny reader | Small reader |
|---|---|---|
| Chinese, 3,662 letters, SimSun | 99.15% | **99.51%** |
| Chinese, the same, YaHei | 99.86% | 99.86% |
| English, 5,047 letters, Georgia | 99.58% | 99.58% |
| Slowest passage (up to 320 characters) | 0.14 s | 0.54 s |

- The lowest single sample was a Chinese book passage at 95%, below the URD's
  98%: marks such as "……" were lost, not words. The tiny reader also misread
  rare characters (愠, 罔).
- PaddlePaddle's own files with their own settings, in the app's code, read the
  same samples a little better: English 99.92%, YaHei 99.95%, in the same time.
- Loading both models takes 0.17 s and reading adds about 115 MB of memory,
  nearly all given back afterwards.
- Kindle, with its page open, can be captured: not black, not hidden.
- ONNX Runtime 1.32.0 and sherpa-onnx's own 1.28.2 load in one process, in
  either order.

### Decision: how the text is read

**PP-OCRv6's tiny finder (1.8 MB) and small reader (21.2 MB), run directly with
ONNX Runtime.** Windows' reader is out: it misses code and mixed text, reads
only languages whose pack is installed, and would need two passes to know the
language. RapidOCR's own package is out: it brings 126 MB of image library for
steps that short code of ours does as well.

The cost: a 23 MB download once, and about 23 to 46 MB more installed program.

### Features

**F1. Freeze and drag** (`ui/screen_box.py`)

- On the hotkey (`screen_lookup`, Ctrl+Alt+R) or the tray's **Look up from the
  screen**, an open popup closes, each screen is captured once, and a window on
  each shows that picture dimmed. The dragged box shows it at full brightness,
  with an outline, a cross pointer, and one line of help.
- Letting go of a box of at least 8 by 8 pixels reads it. Esc, a right-click,
  a smaller box, or another program coming to the front cancels.
- The part is cut from the picture in the screen's own pixels, so display
  scale changes nothing. A box stays on the screen where it began.
- Settings, General lists the hotkey beside the others.

**F2. The reader** (`lookup/screen_reader.py`)

- Finder, then reader line by line, off the GUI thread, on the lookup worker.
  It loads at the first use and is let go one minute after the last.
- Pixels are copied out of Qt's pictures before use: the trial crashed when a
  picture was freed while its pixels were still read.
- A box larger than the finder takes well is scaled down for finding only; the
  reader always sees the original pixels.

**F3. Lines into text** (`lookup/lines_into_text.py`)

- Lines are ordered top to bottom, then left to right. A line that runs to the
  text's right edge continues into the next one: joined with a space, or with
  none between Chinese characters; a word cut by a hyphen is put together.
- A line that ends well before the edge keeps its line break, so code, lists
  and chat messages keep theirs. Indentation in code is kept roughly.

**F4. The models** (`recognition/models.toml`'s form, `app/model_download.py`)

- Never in the installer (RE5). The first use asks: "Reading text from the
  screen needs a 23 MB download", with **Download** and **Not now**. Files are
  pinned by address and SHA-256, taken from PaddlePaddle's own pages at build
  time (B4), and measured again if they are not the files measured here.
- They live in the speech models' folder, and move and are removed with it.

**F5. A lookup like any other** (`app/lookups.py`)

- `look_up_text(text)` enters after the selection step: private parts, length,
  translation, languages, speaker buttons, history and saving are the same code.
- New states in the popup: reading the picture; no text found, with a note that
  some programs hide their windows from capture; the download offer.

**F6. Edit** (`ui/lookup_popup.py`)

- **Edit** turns the text into a field, all of it, with the cursor in it.
  **Translate** or Ctrl+Enter sends it through the privacy check again; Esc
  goes back to the lookup as it was. While editing, a click elsewhere does not
  close the popup, so a correction is not lost.
- The corrected lookup is a new entry in the history and the saved file.
- **After Josh's first try (2026-12-29):** a text too long for the popup scrolls
  instead of being cut, so a mistake far down can be found; and the popup opens
  beside the box, not over it -- below, above, right or left, the first side
  with room for a long text and translation, so it does not change sides when
  the translation comes. Where no side has room, it covers as little of the box
  as it can.
- **After his second try (2026-12-29):** a lookup that finds no selected text, or
  cannot read it, tells this hotkey, as it is set in Settings: the program
  probably does not share its selection. A **Read it from the screen** button
  there, and in the offer to read by copying, freezes the screen at once. In the
  offer it comes second (Josh's order): **Read it by copying**, **Read it from
  the screen**, **Always read it by copying**, **Don't copy**. Copying stays the
  first choice: it is exact, and takes the part of a selection out of sight.

**F7. Words and logs**

- New words in English, Simplified and Traditional Chinese.
- The log gets the time of each step, the box's size, the number of lines and
  the outcome. Never the text, the picture, or the name of a window.

### Known limits

- The mouse is needed to draw the box.
- Very small text, handwriting, vertical text and tilted photos read badly.
- Two columns in one box are mixed line by line: draw one box for each.
- English and Chinese are promised and measured. The model also knows Japanese
  and many Latin-script languages; those are not tested here.

### Order of work

1. F2 and F3 with the samples as tests: the accuracy first, on real screens too.
2. F4, then F5: a lookup from a picture file, end to end.
3. F1, F6 and F7.
4. Guides, README, notices, packaging; then Josh's three real lookups.

### Checks

- Each URD success criterion, in the suite. The accuracy ones on the samples:
  Kindle and chat at least 98%, VS Code at least 95%, each kind's average.
- Real screens: Josh's three uses, compared by eye.
- **Subtitles are not slowed:** a recorded WAV is recognized while boxes are
  read; the real-time factor and final times stay within their targets.
- Peak memory during a session with a screen lookup stays within its target.
- The no-trace scan covers a screen lookup: no picture, no text, one request.
- Two screens and 100, 150 and 200% scale, with stand-in screens.
- Both ONNX Runtimes in the packaged app; the notices list the new parts.

### Measured, 2026-12-29

- **Subtitles are not slowed.** Two sessions of two minutes on the design-target
  PC, both sources, translation off: without boxes, and with a box read about
  every 5 seconds (29 boxes, mean 0.24 s, slowest 0.70 s). Words on time: 100%
  and 100%; final lines on time: 98% and 98%; average CPU 17.4% and 20.9%; peak
  memory 449 MB and 659 MB (target 1,536 MB).
- **No trace.** A real reading of a drawn picture left no text and no picture on
  the disk, also after a forced end, and only the translator was reached.
- **Real screens.** A window of the check's own, on Josh's two screens (175% and
  125% scale): captured, cut and read without a mistake; the screens froze
  within 0.25 s.
- **Packaged.** Both ONNX Runtimes work in the one-folder build, which grew from
  190 to 213 MB. `EasyAcross-cli --read-picture FILE` is the check.
- **Released in 0.4.0.** In a clean Windows Sandbox the installed app read a
  picture: "The old lighthouse keeper wrote 42 lines".

### Boundaries and targets

- **B1:** touched, not widened (see the URD). **B4, B5:** ONNX Runtime is MIT,
  the models Apache-2.0 (PaddlePaddle's model pages, read 2026-12-29); recorded
  before they are added.
- **B2, B3, B6:** not touched.
- Performance targets changed: none. Speech recognition is unchanged, so no PC
  test.
