# The microphone turns itself off

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-01. It was left
out of the source switches ([source switches](source-switches.md), "Out of
scope") as an idea of its own.

## User requirements (URD)

**Status: confirmed by Josh, 2027-01-01, with both open points at their defaults.**

### The need

The user forgets that the microphone is on, and it stays open for hours in a
quiet room. Josh chose this on 2027-01-01 as the first of two features. The
second, "use the microphone only while I talk", comes after it, because this
one cannot help there: other people's words are words too, so the microphone
stays on while they talk.

### Requirements

1. **One new setting,** on the Sources page under the microphone: "Turn the
   microphone off by itself", with the choices Never, After 5 minutes, After
   10 minutes and After 30 minutes. **The default is Never.**
2. **What counts as silence: no line from the microphone.** The time starts
   when the microphone begins to listen, and starts again at each line that
   the window shows from it. Noise that gives no words does not count as
   speech, and neither does an echo of the PC's sound, which is never shown.
3. **When the time is over, the microphone is let go,** exactly as with a
   click on Mic: Windows shows it as unused, PC audio goes on, and "Mic off"
   shows in the window.
4. **The user is told once, with one click to undo it:** "The microphone
   turned off after 10 minutes without words", with Turn on and OK. It shows
   in the subtitle window and stays until it is answered. With the window
   locked or hidden, it is a Windows notice, and a click on it turns the
   microphone on.
5. **It holds for this session only.** The user's own choice for the
   microphone is not changed: the next Start opens it again, if it was on.
6. **It never turns on by itself.** While it is off the app hears nothing
   from it, so only the user can turn it on: by the button in the message,
   Mic, the tray, Settings or Ctrl+Alt+M. The time then starts from zero.
7. **Every switch stays in step:** the window, the tray and Settings show the
   microphone as off.
8. **Only the microphone.** PC audio never turns off by itself.

### What it costs the user

After it has turned off, the first words they say are lost until they turn it
on again. This also holds for a saved transcript or audio file. So the setting
is off by default, its help text says this, and the message stays.

### Who and where

Josh and the friends who use the tool, on every PC it runs on.

### Success criteria

- With 5 minutes chosen and nobody speaking, the microphone is let go within
  5 seconds of the fifth minute, and Windows shows it as unused.
- Someone who speaks at least once in that time never loses a word to it.
- With Never, nothing is different from today.

### Checked by tests in seconds (gate item 5)

A test sets the clock, so no test waits for minutes.

- No line for the whole time: the microphone is switched off, once.
- A line just before the end starts the time again; an echo does not.
- PC audio lines do not count, and PC audio keeps running.
- After Turn on, the time starts from zero.
- The saved settings still have the microphone on, and the next Start opens it.
- Never, a stopped session and a microphone already off do nothing.
- Window locked or hidden: a Windows notice, whose click turns it on.

### Open points (Claude's defaults; change any at review)

1. **No warning before it turns off** (default): one message after it, with an
   undo, interrupts less. The other choice: a message 30 seconds before, with
   Keep it on.
2. **A change of the setting during a session applies at once** (default),
   counted from the last line.

### Boundaries

None is touched. It listens less, never more (B1), and only lets the device
go, with no change to its settings (B3). The performance targets stay.

### Out of scope

- Using the microphone only while the user talks, such as by holding a key:
  the next feature.
- Telling the user's voice from other voices (B6).
- Turning the microphone on by itself.

## Product requirements (PRD)

**Status: confirmed by Josh, 2027-01-01; built the same day, waiting for his check by hand.**

Path A (build), on `feat/microphone-off-by-itself`.

### The one design choice

**"Off by itself" is a state of the session, not the user's choice.** Today
one saved setting says both whether the microphone listens and whether the
user wants it. If this feature wrote to it, a preset saved at that moment, or
the next Start, would keep the microphone off. So the controller holds a
second, unsaved fact, "the microphone rests". The window, the tray and
Settings show the microphone as off while it rests; the saved setting stays
on. Turning it on, turning it off by hand, or Stop ends the rest.

### Features

**F1. The timer** (new `app/quiet_microphone.py`)

- It holds the time of the last sign of life: the microphone began to listen,
  or a new line from it was shown. A translation that arrives for an old line
  is no new line. Echoes and filler sounds never become lines, so they are
  left out without any code here.
- The time starts when the device is open, not while the speech model loads.
  A device that comes back after it was unplugged does not start it again.
- A sentence in progress is waited for, so a long one is never cut off (found
  while building). With speakers, an echo being heard can delay the end the
  same way, until its sentence is over.
- It looks once a second, and only while a session runs, the microphone
  listens and the setting is not Never. The clock is given to it, so tests
  set the time.

**F2. The rest** (`app/controller.py`)

- When the time is over, the microphone's stream is stopped the way a click
  on Mic stops it: an open sentence is kept as a line, the device is let go,
  and "Mic off" shows.
- Mic, the tray, Settings and Ctrl+Alt+M act on what the user sees: while it
  rests, each turns it on.
- The log gets one line with the time and the source, no text (B1).

**F3. The message** (`app/notices.py`, the window's message bars)

- In the window: "The microphone turned off after 10 minutes without words.",
  with Turn on and OK. It stays until answered, and goes when the microphone
  is turned on another way, or at Stop. A screen reader hears it once.
- With the window locked or hidden, or another question showing in it: a
  Windows notice, "... Click here to turn it on."

**F4. The setting** (`config/defaults.toml`, `ui/settings_sources.py`)

- `[microphone] off_after_minutes = 0`; 0 is Never, and 5, 10 and 30 are the
  other choices. An existing install starts at Never with nothing to migrate.
  Any other number in the file counts as Never.
- A list under Input on the Sources page, with its purpose for the mouse and
  the screen reader, and this help: "When the microphone hears no words for
  this long, it turns off until you turn it on again or start a new session.
  What you say while it is off is not shown or saved. Other people's words
  keep it on too."
- Restore defaults and Reset all settings know it. Presets do not hold it.

**F5. Words and documents**

- Both Chinese catalogs. `docs/requirements.md` gets a Settings Contract row;
  `README.md` and both friends' guides get a short part; `llms.txt` and
  `MEMORY.md` follow.

### First, a split of its own

`ui/subtitle_window.py` has 426 bytes left under the 32 KB ceiling (BD-4), and
F3 adds a third message bar to it. So the message bars move to a file of their
own, `ui/window_bars.py`, in a separate commit before any feature code, with
no change in what the window does.

### Boundaries, targets and rules

- **Boundaries touched: none.** B1: it listens less. B3: the device is only
  let go.
- **Targets changed: none.** **PC-test impact: none:** the model, its speed
  and its accuracy are the same.
- **Rules:** CA1 (a source switch), SE2 and SE3 (Start and Stop), DI3 and DI4
  (marks, tray), UX10 (the message and the list by keyboard and by ear).

### Checks, each seen to fail before its code

- **The timer,** with a set clock: due at the time and not a second before; a
  new line starts it again; a translation, a PC audio line and a returning
  device do not; Never, no session and no microphone are never due.
- **The controller,** with its fake session: the stream is stopped once; the
  setting and a preset saved meanwhile still have the microphone on; the next
  Start opens it; each of the four ways turns it on; a switch-off by hand is
  kept.
- **The message:** the bar, the two buttons, the notice while locked, hidden
  or busy with another question, and its going away at Turn on and at Stop.
- **The session's own code,** with a fake device: the device is closed, and a
  sentence in progress becomes a line.
- **The setting:** kept, restored, read back; a wrong number is Never.
- **The usual gates:** every control's name, purpose, focus and size; all
  windows at larger text; the raw-value scan; three languages; no subtitle
  text on disk.

### Checked by hand

Josh runs a test version with 5 minutes: he stays quiet, sees the message,
looks that Windows shows the microphone as unused, and turns it on again.
Nothing is merged before that.
