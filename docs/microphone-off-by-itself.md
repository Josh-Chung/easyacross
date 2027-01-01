# The microphone turns itself off

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-01. It was left
out of the source switches ([source switches](source-switches.md), "Out of
scope") as an idea of its own.

## User requirements (URD)

**Status: draft, waiting for Josh's review.**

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
