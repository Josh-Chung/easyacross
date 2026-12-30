# Review reminder: a notice when cards are due, and starting with Windows

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-30, the day
version 0.5.0 brought the review ([lookup-study.md](lookup-study.md)). Its
requirement 12 said "The app never reminds"; Josh asked for a reminder. Once
built, this document replaces that requirement.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-30,** with the six open points as they are.

### The need

Spaced repetition works only if the review happens on the day a card is due.
Today the number of due cards shows only in the **Lookups...** window, so
whoever forgets to open it forgets the review too. The app can remind only
while it runs, and it does not start with Windows.

Josh's choices (2026-12-30):

- **A reminder, and starting with Windows** as a setting ("start with B").
- **No card due, no notice.**
- **Opening the app again shows the subtitle window,** and the window gets a
  button that hides it.
- **The user chooses the notice's time;** 12:00 noon by default.

### Requirements

**The notice**

1. When cards are due, one Windows notice says how many: "5 cards are due
   today." Clicking it opens the review.
2. No notice when there is no card, when none is due, or when the user has
   already answered a card that day.
3. One notice a day at most, also when the app is restarted.
4. No notice during a session: it waits until the session stops.
5. The notice holds the number only, never the text of a card: other people may
   see the screen, and Windows keeps notices in its notification center.
6. A switch in Settings, **Remind me when cards are due**, on by default, and
   beside it the time, on the hour, 12:00 noon by default. The notice comes at that
   time, or soon after the app starts or the PC wakes if that is later the same day.
   The number in the tray menu and in **Lookups...** does not wait for it.

**The tray menu**

7. While cards are due, the menu has **Review (5 due)**, which opens the review.
   With none due, the line is not there. It does not depend on the switch.

**Starting with Windows**

8. A switch in Settings, **Start EasyAcross when Windows starts**, off by
   default. It is for this Windows user only and needs no admin rights.
9. Started this way, the app opens in the tray only: no window opens, nothing is
   downloaded, and no session starts. The microphone and the PC's audio are not
   listened to until the user starts a session.
10. The switch shows what is true: if the user turned the app off in Windows' own
    list of startup apps, Settings says so.
11. Uninstalling removes the app from Windows' startup. An update keeps the
    choice.

**One copy at a time**

12. Opening the app while it already runs shows the running app's subtitle window
    instead of starting a second copy. Today nothing prevents two copies; they would compete
    for the hotkeys and write the same settings and cards. Starting with Windows
    would make that common.

**Showing and hiding the subtitle window**

13. The window has a **Hide** button in its top right corner, always there, at every
    width and during a session too, with two exceptions (Josh, 2026-12-30): a locked
    window, and the theme Outline only during a session while the mouse is not over
    the window. It does
    what Ctrl+Alt+H does today: the window goes, and the app stays in the tray.
14. Hiding never stops a session: subtitles are still made, and saved where saving
    is on. The button's tooltip says that the app keeps running, and how to bring
    the window back.
15. The first time the button is used, one notice says the same, so nobody thinks
    the app has quit.
16. A locked window has no buttons, as today; Ctrl+Alt+H and the tray hide it.

### Privacy

- Nothing new leaves the PC, and no text is written anywhere new.
- The disk gets two new facts: the date of the last notice, and that the notice
  about **Hide** was shown.

### Who and where

Josh and his friends, on Windows 10 (22H2) and Windows 11. No new download and
no new package. Everything in English, Simplified and Traditional Chinese.

### Success criteria

- With a made-up clock: cards due gives exactly one notice that day, also after a
  restart; the next day with cards due gives one more.
- No notice before the chosen time, one at it, and one soon after a later start.
- No notice with no cards, none due, a card already answered that day, **Save
  lookups** off, or the switch off.
- With a session running, no notice; after Stop, the one that waited.
- The notice's words hold no text of any card. The no-trace scan still passes.
- With the start switch on, the app is in the tray after signing in to Windows,
  with no window, no session and no audio device open. With it off, or after
  uninstalling, nothing is left in Windows' startup.
- Opening the app a second time leaves one copy running, with its subtitle window
  showing, also when the window was hidden.
- **Hide** hides the window, also during a session, which goes on without losing a
  line. The button fits at every window width, in all three interface languages.
- The memory and CPU the app uses while it waits in the tray are measured on
  Josh's PC and told in the guide.

### Open points (Claude's defaults; change any at review)

1. **A new time counts from the same day,** but never brings a second notice that
   day.
2. **A card starred today causes no notice by itself.** It is due the same day,
   and a notice minutes after the star would only disturb. It still counts in the
   number.
3. **A missed notice is not made up for.** If the app does not run between the
   chosen time and midnight, that day has no notice. The cards stay due, and the
   next day's notice counts them.
4. **Windows' own rules win.** While Do not disturb is on, Windows puts the notice
   in its notification center without showing it. The app does not go around that.
5. **The app does not offer to start with Windows by itself.** The guide and the
   setting tell about it.
6. **Opening the app by hand always shows the subtitle window,** also when it was
   hidden at the last Quit. This changes row 24 of the Settings Contract, where a
   hidden window stays hidden at the next start: with a **Hide** button, someone
   would hide the window, quit, open the app again and see nothing. Starting with
   Windows stays quiet, for those who use lookups only.

### Left out

Several reminders a day, a snooze button, different times on different days, reminders by email or on a
phone, a number on the tray icon, and a wake-up while the app is closed.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-30; built and tried by him
the same day.**

### What was measured (Josh's PC, 2026-12-30)

| Question | Answer |
|---|---|
| Can a second copy find the first and tell it? | Yes, in 0.05 ms, with a named Windows event; free again once the first closes it |
| Does **Hide** fit in the row of buttons? | It adds 58 to 62 pixels. The row then needs 584 of the default window's 640 pixels in English, 533 to 546 in Chinese, before the window's edges |
| What does the app use while it waits in the tray? | Version 0.5.0, 30 minutes after its start: 0.1% of the CPU, 234 MB of memory. The built app started with Windows: 0.1% once it is up, 20 seconds after the start, and 303 MB |

How Windows keeps startup apps: the list is the registry's
[Run key](https://learn.microsoft.com/en-us/windows/win32/setupapi/run-and-runonce-registry-keys)
(read 2026-12-30), a command of at most 260 characters. Turning an app off in
Windows' own list leaves that entry and marks it in a second key,
`StartupApproved`, whose form Microsoft does not document. So the app only reads
that mark, and never writes it.

### Features

**F1. When to remind** (`lookup/reminder.py`, Qt-free)

- One question with a made-up clock in the tests: is it time now? Yes, when the
  switch is on, the chosen hour has come, a card is due that was not starred
  today, no session runs, and today was neither reminded nor reviewed.
- The last day reminded or reviewed is kept in `review_reminder.json` beside the
  settings: one date for both, since an answered card ends the day's need for a
  notice. If the file is lost or damaged, the worst is one more notice.

**F2. The notice** (`app/review_reminder.py`)

- Asked 10 seconds after the start, then once a minute, and when a session stops.
  A minute's look costs next to nothing and also covers a PC that was asleep.
- "1 card is due today. Click to review." or "5 cards are due today. Click to
  review.", through the tray's notices as they are now. A click opens
  **Lookups...** in its review.
- A click on an older notice, after another has been shown, does nothing, as with
  the app's other notices. The tray menu still has **Review**.

**F3. The tray menu** (`ui/tray.py`)

- **Review (5 due)** above **Lookups...**, only while cards are due. The number
  changes with each answer, star and new day.

**F4. Settings, General** (`ui/settings_general.py`)

- A new group **Review**: **Remind me when cards are due**, and **Time** with the 24
  full hours, shown as the PC shows its time.
- With **Save lookups** off, a line says that cards need it.
- In the group **Start-up**: **Start EasyAcross when Windows starts**, with "Only the
  tray icon appears. No session starts, also when Start a session when the app
  opens is on."
- Both are put back by **Restore defaults** and **Reset all settings...**. The date in
  `review_reminder.json` stays.

**F5. Starting with Windows** (`infra/windows_startup.py`)

- The switch writes or removes one entry, `EasyAcross`, in this user's Run key: the
  installed program with `--with-windows`. The registry is the only place the
  choice is kept, so the switch cannot disagree with it.
- Turned off in Windows' own list, the page says "Turned off in Windows' startup
  apps", with a button that opens that list. The app never turns itself back on.
- With `--with-windows`: the tray icon only. No window, no session, no question
  about a missing speech model; that question comes when a session is started.
- Run from the source code, the switch is grayed out: there is no installed
  program to start.
- The uninstaller removes the entry (`packaging/realtime_subtitles.iss`).

**F6. One copy** (`app/one_copy.py`)

- Before anything else is loaded, the app takes a named Windows event, so a second
  copy ends within a second (8 seconds when it first loaded the rest). If it is
  taken, the new copy signals it and ends; the first shows its subtitle window.
- Only for the app itself: the command-line checks run beside it as before.
- **Restart now** lets go of the event before the new copy starts. The app opened
  while the old copy is still finishing a session opens as soon as that is done.
- Version 0.5.0 and earlier do not know the event, so the check works between
  copies from this version on. The installer closes an older copy anyway.

**F7. The Hide button** (`ui/window_controls.py`)

- **Hide** in the top right corner, apart from the row of buttons, so nothing pushes
  it away or moves it. The status marks end to the left of it. Its tooltip: "The app keeps running in the tray,
  and so does a session. Ctrl+Alt+H or a click on the tray icon brings the window
  back.", with the hotkey the user has set.
- In a narrow window the row gives way, never **Hide**: **Presets** moves into the
  language menu, as today, a little sooner than now; then the language button goes
  without the language's name.
- The theme Outline only clears its buttons away during a session until the mouse is
  over the window, and **Hide** goes and comes back with them.
- Locked, the window lets every click through to what is behind it, so no button can
  work there, and none shows.
- The first click also shows that as a notice, once; `review_reminder.json` keeps
  that it was shown.

**F8. The window when the app opens** (`app/controller.py`)

- Opened by the user, it always shows the subtitle window. This changes row 24 of
  the Settings Contract. The `shown` setting stays in the file for now, unread at
  the start, so going back to an older version still works.

**F9. Words, guide and logs**

- English, Simplified and Traditional Chinese, following the term list.
- The guides: the reminder, starting with Windows and what it uses, **Hide**, and
  the "Lookups only" part, which says today that a hidden window stays hidden.
- The log gets that a notice was shown and how the app was started; never a text.

### Settings Contract

| Row | Change |
|---|---|
| 24, Subtitle window shown | Always shown when the user opens the app; not when Windows starts it |
| New: Review reminder | On, 12:00 noon |
| New: Start with Windows | Off |

### Known limits

- Do not disturb and Windows' notice settings can keep the notice from showing.
  Windows then does not tell the app, so that day counts as reminded.
- No notice while the app does not run.

### Order of work

1. F6 and F8, with F7: opening, hiding, showing.
2. F1, F2 and F3.
3. F5, F4 and the uninstaller.
4. Guides, README, requirements; then Josh tries it.

### Checks

- Each URD success criterion, in the suite; the clock and the registry are made up
  there, so no test touches Windows' real startup list.
- The date and hour across midnight, a month's end, a year's end, a clock set back
  and a PC that slept past the hour.
- Two real copies of the built app, and **Restart now**.
- In the clean Sandbox: the entry is there after the switch, gone after
  uninstalling, and kept by an update.
- By hand, with Josh: a real notice and a click on it, signing in to Windows with
  the switch on, and turning the app off in Windows' own list.
- Every new word and state in the check for English left in Chinese; **Hide**
  seen and clicked at every width, in every theme, with and without a session, in
  three languages, and gone in its two exceptions only.

### Found in Josh's try, 2026-12-30

- Everything works, but Windows' startup apps and Task Manager showed PyInstaller's
  icon: the program file had none of its own. The build now draws the tray's mark
  into both programs (`packaging/make_icon.py`), so Explorer and the Start menu show
  it too.
- **Released in 0.6.0** (2026-12-30). **Restart now** was pressed in a built app first: it
  closed and opened again by itself.
- In the clean Sandbox, 0.5.0 updated to this build: the startup entry stayed, and
  uninstalling removed it.

### Boundaries and targets

- **B1-B6:** not touched; no new package or model. No device is opened by a start
  with Windows (B3).
- **Performance targets changed:** none. No PC test.
