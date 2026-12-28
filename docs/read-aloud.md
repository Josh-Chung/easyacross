# Read aloud: hear a lookup

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Issue #7
asked for it, and [selection-translation.md](selection-translation.md) left it
for later.

## User requirements (URD)

**Status: waiting for Josh's review.**

### The need

Issue #7 (Josh): "Maybe text to spell also." A lookup shows what a text means,
not how it sounds. Someone learning a language needs both: to say the word, and
to know it when they hear it.

Josh's choices (2026-12-29):

- **Lookups only.** Speaking the subtitles, like a live interpreter, stays a
  possible later feature.
- **Windows' own voices first.** Natural voices, which need a download, can
  come later behind the same buttons.
- **During a session, subtitles stop listening while the voice reads,** or
  better: the app hears everything except its own voice, if a test shows that
  it works.

### Requirements

1. **Two speaker buttons in the lookup popup:** one beside the selected text,
   one beside its translation. A click reads that text aloud, in the language
   it is in.
2. **Only a click reads.** Nothing is ever read by itself.
3. **The same button stops it.** So do the other speaker button, which then
   reads its own text, closing the popup, a new lookup, and quitting the app.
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

1. **The popup only,** not the lookup history window. The history can get the
   same buttons later.
2. **The app picks the voice:** the one Windows uses for that language, with
   no list to choose from.
3. **Normal speed only.** A slower speed for learners would be a small
   addition: say so if you want it now.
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
