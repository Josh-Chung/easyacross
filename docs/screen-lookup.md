# Screen lookup: look up text you cannot select

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Issue #7
asked for it, and [selection-translation.md](selection-translation.md) left it
for later. OCR (optical character recognition) is reading text from a picture.

## User requirements (URD)

**Status: waiting for Josh's review.**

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
