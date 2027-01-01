# Hold to talk

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-01: the second
half of Josh's choice C. The first half is
[the microphone turning itself off](microphone-off-by-itself.md).

## User requirements (URD)

**Status: confirmed by Josh, 2027-01-01.**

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
   dropped in memory: never recognized, shown, translated or saved. A saved
   audio file has silence there, so its times stay right.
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

## Product requirements (PRD)

**Status: confirmed by Josh, 2027-01-01; built the same day, checked by hand by him the same day.**

Path A (build), on `feat/hold-to-talk`.

### The design

**In a session the microphone has three states, not two:** on, ready and off.
Ready is new: its device is open, and what it hears is dropped unless the key
is down. Hold to talk turns "off" into "ready". The user's own switch stays
on or off, so presets, the next Start and the timer need no new rule.

**The sound is dropped as soon as it is read,** in the capture thread, before
the recognizer and the audio file, where the app's own voice is already left
out (`pipeline/own_voice.py`). Silence of the same length takes its place.
Nothing later has to know, so nothing later can leak it.

**The capture thread looks at the key itself,** after each read of the device,
about every 10 ms; a first trial never waited more than 16 ms between two
looks. So no click or repaint in the window can delay a press.

### Features

**F1. The key** (new `pipeline/hold_to_talk.py`, `infra/key_state.py`)

- One small object holds the key and whether the microphone is on, and answers
  "is it heard now?". Heard means: on, or the key down, or let go less than
  0.3 s ago.
- Windows is asked about the one chosen key, and only in the ready state. The
  function that asks is given to it, so tests press no real key.

**F2. Ready** (`app/live.py`, `pipeline/session.py`, `pipeline/stream_worker.py`)

- Mic off with hold to talk on: the stream goes on, ready. Mic on: heard at
  once, with no device to open. Hold to talk turned off while ready: the
  device is let go, as Mic off does today.
- A session that starts with the microphone off opens it ready.
- The microphone's speech model stays loaded, so a press never waits for it. A
  missing one is offered for download as for a microphone that is on.
- When "Turn off by itself" ends, the microphone becomes ready.

**F3. The marks** (`ui/subtitle_model.py`)

- "Mic off: hold Right Ctrl to talk" with today's ring and slash; "Hearing
  you" with a filled dot inside a ring. They reach the window on the queue the
  lines use. They are not logged, and not announced at each press.

**F4. The switch and the key** (`config/defaults.toml`, `app/controller.py`,
`ui/tray.py`, `ui/settings_sources.py`)

- `[hold_to_talk] enabled = false` and `key = "right_ctrl"`; the others are
  `right_alt`, `right_shift`, `f8` and `f9`. An unknown key counts as Right
  Ctrl. An existing install starts at off, with nothing to migrate.
- A check box and a list under the microphone's settings, each with its
  purpose; the switch also in the tray, under Microphone. Help: "While the
  microphone is off, hold the key to be heard. To catch your first word the
  microphone stays open during a session, so Windows shows it as in use; what
  it hears while the key is up is dropped at once."
- Restore defaults and Reset all settings know both. Presets do not hold them.

**F5. Words and documents:** both Chinese catalogs, a Settings Contract row,
`README.md`, both friends' guides, the data flow diagram, `llms.txt` and
`MEMORY.md`.

### Beside a meeting app's own key

The app only looks at its key and never takes it, so a meeting app gets every
press too. The same key in both works for both; with two different keys, each
app follows its own. Teams uses Ctrl+Space, Zoom and Google Meet Space (their
guides, read 2027-01-01). Space is not offered here: the key works in every
program, so each typed space would let the microphone be heard. Josh uses Zoom:
there F8 and Space together work for both, and with Right Ctrl and Space Zoom
stays muted (his try, 2027-01-01). The guides say to choose F8 with Zoom; Right
Ctrl stays the default.

### First, a split of its own

`ui/subtitle_window.py` has 560 bytes left under the 32 KB ceiling, and the new
mark must be drawn there. So drawing the marks' icons moves to
`ui/mark_icons.py` first, in its own commit, with no change to see.
`app/controller.py` has about 2 KB left: the new logic goes in its own file,
and its size is checked after each edit.

### Boundaries, targets and rules

- **Boundaries touched: none.** B1: what is dropped is never kept. B3: the
  device is opened as today.
- **Targets changed: none. PC-test impact: none:** a ready microphone costs the
  processor and memory about what one that is on costs today.
- **Rules:** CA1, CA3, SE2, SE3, DI3, DI4, UX10.

### Checks, each seen to fail before its code

- **No leak:** with the key up, a loud known sound reaches neither the
  recognizer nor the audio file, which get silence of the same length.
- **Whole words:** the first piece read after the press and all of the 0.3 s
  after the release get through.
- **The three states:** every change between them, by Mic, the hotkey, the
  tray, Settings and the timer; in a running session, at Start, and with the
  key already down. With hold to talk off, the device is let go.
- **Beside other keys:** the key counts while others, such as Space, are down.
- **Only when needed:** no key is asked about while stopped, on, or with the
  switch off. The log holds no press.
- **The marks,** the two settings, three languages, and the usual gates.

### Checked by hand

Josh tries a test version: with the microphone off, one sentence with the key
up and one with it down; then with the microphone on; then another key. He
looks that the first and the last word are there. In a Zoom meeting, muted
there, he holds Right Ctrl and Space together. Nothing is merged before
that.

### Measured

From the press to the first sound in the saved file: 0 ms in six tries, with a
made-up key and voice (2027-01-01). The piece being read at the press, about
10 ms long and more on a busy PC, gets through whole.

Josh's checks with the real key and microphone (2027-01-01):

- Key up, no line; key down, the first and the last word are there; microphone
  on, the key does nothing; another key works.
- Zoom, muted: Right Ctrl and Space, subtitles only; F8 and Space, both.
- With Task Manager (run as administrator) in front, Windows hides the key and
  the mark keeps saying "Mic off". Ctrl+Alt+M works there. The help in Settings
  and the guides say so.
