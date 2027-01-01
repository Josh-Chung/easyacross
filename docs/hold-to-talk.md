# Hold to talk

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-01: the second
half of Josh's choice C. The first half is
[the microphone turning itself off](microphone-off-by-itself.md).

## User requirements (URD)

**Status: draft, waiting for Josh's review.**

### The need

When people near the user talk, their words get into the user's subtitles. The
app cannot tell voices apart, and a timer cannot help, since other people's
words keep it from ending. Ctrl+Alt+M helps only if the second press is never
forgotten.

Josh's choices (2027-01-01): **hold a key to talk**, over a press that ends by
itself and over learning the user's voice; **the microphone stays ready**
between talks, over being released; **Right Ctrl alone**, and the key can be
changed; **the key works only while the microphone is off**, and does nothing
while it is on (his own idea, at the review of the first draft).

### Requirements

1. **A new switch, "Hold to talk",** on the Sources page and in the tray menu.
   **Off by default;** off, nothing is different from today. It applies at
   once in a running session, and is remembered.
2. **With it on, the key works while the microphone is off:** the microphone is
   heard as long as the key is down. **While the microphone is on, the key
   does nothing:** everything is heard, as today. So Mic and Ctrl+Alt+M change
   between a long talk and short answers. The key works in every program, with
   the subtitle window locked or hidden too.
3. **The first word is not lost.** With hold to talk on, a microphone that is
   off stays open during a session, so it is heard from the moment of the
   press.
4. **The last word is not lost.** It is heard for 0.3 seconds after the key is
   let go. Then the sentence ends as a line in the usual way.
5. **What is said with the microphone off and the key up goes nowhere.** It is
   dropped in memory:
   never recognized, shown, translated or saved. A saved audio file has
   silence there, so its times stay right.
6. **The key is chosen on the Sources page:** Right Ctrl (the default), Right
   Alt, Right Shift, F8 or F9. The program in front gets the key too.
7. **The window shows the state:** "Mic off: hold Right Ctrl to talk" while the
   key is up, and "Hearing you" while it is down, different by more than
   color. With the microphone on there is no mark, as today. A screen reader
   does not speak at each press.
8. **To let the device go during a session,** the user turns hold to talk off
   while the microphone is off. Stop lets it go too, as today.
9. **PC audio is not touched.**

### Privacy

- The app looks only at whether the one chosen key is down, and only while a
  session runs with hold to talk on and the microphone off. It reads no other key,
  and keeps no record of presses, in the log either.
- **"Mic off" then means "not heard", no longer "let go":** Windows shows the
  microphone as in use during the whole session. Only hold to talk changes
  this, and its help text says so, and why.

### Who and where

Josh and the friends who use the tool, on every PC it runs on.

### Success criteria

- With the microphone off, speech with the key up gives no line and no sound in a saved file.
- A sentence that starts right after the press keeps its first word, and one
  that ends at the release keeps its last.
- With the switch off, nothing is different from today.

### Checked by tests in seconds (gate item 5)

The key's state and the sound are the test's own.

- Key up: the recognizer and the audio file get silence of the same length.
  Key down: they get the sound, from the first piece after the press to 0.3
  seconds after the release.
- The switch and the key apply in a running session, and are remembered.
- No key is looked at while stopped, with the switch off or the microphone on.
- With the microphone on, the key changes nothing. Turned on or off while the
  key is down, it follows the new state at once.
- The marks follow the key. With hold to talk off, Mic and Ctrl+Alt+M release
  the device, as today.
- The log holds no presses.

### With "Turn off by itself"

The two work together: when that time is over, the microphone turns off, and
with hold to talk on the key works from then on. Time that the microphone is
off is never counted, as today.

### To measure before the PRD

- Whether the key is seen while a program run as administrator is in front;
  Windows may hide it. If so, the guide says it.
- The delay from the press to the first sound heard.

### Boundaries

None is touched. Less is heard, never more (B1), and no device setting changes
(B3). The performance targets stay.

### Out of scope

- Telling the user's voice from other voices (B6).
- Hold to talk for PC audio; buttons of a mouse or a headset.
