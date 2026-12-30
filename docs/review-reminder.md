# Review reminder: a notice when cards are due, and starting with Windows

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-30, the day
version 0.5.0 brought the review ([lookup-study.md](lookup-study.md)). Its
requirement 12 said "The app never reminds"; Josh asked for a reminder. Once
built, this document replaces that requirement.

## User requirements (URD)

**Status: waiting for Josh's review.**

### The need

Spaced repetition works only if the review happens on the day a card is due.
Today the number of due cards shows only in the **Lookups...** window, so
whoever forgets to open it forgets the review too. The app can remind only
while it runs, and it does not start with Windows.

Josh's choices (2026-12-30):

- **A reminder, and starting with Windows** as a setting ("start with B").
- **No card due, no notice.**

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
6. A switch in Settings, **Remind me when cards are due**, on by default.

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

12. Opening the app while it already runs brings the running one forward instead
    of starting a second. Today nothing prevents two copies; they would compete
    for the hotkeys and write the same settings and cards. Starting with Windows
    would make that common.

### Privacy

- Nothing new leaves the PC, and no text is written anywhere new.
- The disk gets one new fact: the date of the last notice.

### Who and where

Josh and his friends, on Windows 10 (22H2) and Windows 11. No new download and
no new package. Everything in English, Simplified and Traditional Chinese.

### Success criteria

- With a made-up clock: cards due gives exactly one notice that day, also after a
  restart; the next day with cards due gives one more.
- No notice with no cards, none due, a card already answered that day, **Save
  lookups** off, or the switch off.
- With a session running, no notice; after Stop, the one that waited.
- The notice's words hold no text of any card. The no-trace scan still passes.
- With the start switch on, the app is in the tray after signing in to Windows,
  with no window, no session and no audio device open. With it off, or after
  uninstalling, nothing is left in Windows' startup.
- Opening the app a second time leaves one copy running, and shows it.
- The memory and CPU the app uses while it waits in the tray are measured on
  Josh's PC and told in the guide.

### Open points (Claude's defaults; change any at review)

1. **No notice before 8:00 in the morning.** A day begins at midnight, so without
   this, someone still at the PC at 0:00 would be reminded at once.
2. **A card starred today causes no notice by itself.** It is due the same day,
   and a notice minutes after the star would only disturb. It still counts in the
   number.
3. **No choice of time.** The notice comes at 8:00, or soon after the app starts,
   whichever is later.
4. **Windows' own rules win.** While Do not disturb is on, Windows puts the notice
   in its notification center without showing it. The app does not go around that.
5. **The app does not offer to start with Windows by itself.** The guide and the
   setting tell about it.

### Left out

Several reminders a day, a snooze button, a chosen time, reminders by email or on a
phone, a number on the tray icon, and a wake-up while the app is closed.
