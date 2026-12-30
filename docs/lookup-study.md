# Lookup study: keep your lookups, find them, learn them

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Josh asked
for a lookup history kept from day to day
([selection-translation.md](selection-translation.md) left it for later), then
chose the widest of three forms: look back, search, and study.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-29,** with the five open points as they are.

### The need

A text worth looking up is often worth learning. Today the **Lookups...**
window forgets everything when the app quits. **Save lookups** writes each
lookup to that day's text file, but the app never reads those files, so finding
an old lookup means opening files by hand, and nothing helps to remember it.

Josh's choices (2026-12-29):

- **Study, not only look back:** earlier days, search, a star, and a review that
  hides the translation.
- **Spaced repetition** chooses what to review: a text comes back just before it
  would be forgotten.
- **Old lookups come back only while Save lookups is on.**

### Requirements

**Look back**

1. While **Save lookups** is on, **Lookups...** also shows the lookups of
   earlier days, grouped by date, newest first. They come from the daily files
   already in the save folder, so lookups saved by earlier versions show too.
2. Each has what today's has: **Copy** and the speaker buttons.
3. The window opens as fast as now, however many files there are: it shows the
   newest first and more on request.

**Search**

4. A search box finds lookups by any part of the text or the translation, in all
   saved days, as the user types. Capital and small letters are the same.

**Star**

5. A star button on each lookup, in the popup and in **Lookups...**. A starred
   lookup becomes a card to learn; clicking again takes the star away.
6. A star needs saving, since a card is kept on the disk. With **Save lookups**
   off, clicking a star says so and offers to turn it on; nothing is kept without
   that click.
7. The same text starred twice is one card.

**Review**

8. **Lookups...** shows how many cards are due today, and a **Review** button.
9. A card shows the text; **Show translation** (or Space) shows the rest. Then
   **Again** or **Got it** (or the keys 1 and 2). The speaker works on both
   sides, so the text can be heard before it is answered.
10. **Got it** brings the card back after 1 day, then 3, 7, 14 and 30 days. After
    the last it is learned: it keeps its star and is not asked again. **Again**
    shows it once more in the same review, and starts from 1 day.
11. A review can stop at any time; every answer so far is kept.
12. ~~The app never reminds: no notice, no sound. The number is there when the
    window is opened.~~ Replaced 2026-12-30: one notice a day
    ([review-reminder.md](review-reminder.md)).

### Privacy

- Nothing new leaves the PC.
- The disk gets one new file: the cards, with their text, translation and
  dates, beside the settings and not in the save folder, which may be a folder
  that syncs. It is written only while **Save lookups** is on.
- A private part the user hid is `[hidden]` on a card, as in the daily file.
- The app never changes or deletes a daily file: they are the user's. Deleting
  a day's file takes that day out of the window; its cards stay until their
  star is taken away.
- With **Save lookups** turned off again, earlier days and cards are not shown,
  and nothing is deleted. **Forget all cards** deletes the cards.

### Who and where

Josh and his friends, on the PCs the app runs on. No new download and no new
package. Everything in English, Simplified and Traditional Chinese.

### Success criteria

- A lookup saved yesterday, by this version or by 0.4.0, shows under its date
  after a restart, and a search finds it by a word of its text and of its
  translation, in English and in Chinese.
- With 10,000 saved lookups in 365 files, the window opens within 1 second and a
  search answers within 0.5 seconds on Josh's PC.
- A card answered **Got it** five times comes back after exactly 1, 3, 7, 14 and
  30 days, then no more; **Again** at any step starts from 1 day. Checked with a
  made-up clock.
- With **Save lookups** off, a disk scan finds no looked-up text, starred or not.
- A damaged or half-written cards file never stops the app or a lookup: the last
  good copy is used, and the damaged file is kept aside.
- A daily file the user edited by hand shows what can be read of it.
- Lookups and subtitles are not slowed.

### Open points (Claude's defaults; change any at review)

1. **A card is the whole lookup,** not one word in it. For a single word, look up
   that word.
2. **The review asks one way:** the text, then its translation.
3. **At most 20 cards in one review,** the longest overdue first; **Review**
   again gives the next 20.
4. **Clear** stays only while **Save lookups** is off. While it is on, the window
   has **Open save folder** in its place, since the daily files are the list.
5. **A day begins at midnight** on the PC's clock.

### Left out

Reviewing from translation to text, one word marked inside a sentence, notes on
a card, statistics, export to Anki, reminders, and cards shared between PCs. Each
can come later if using it shows the need.

### Boundaries and targets

- **B1:** touched, not widened. Picked text reaches the disk only while its own
  saving switch is on, now in two places. The no-trace scan gets the new file.
- **B2-B6:** not touched. **Performance targets changed:** none. Speech
  recognition is unchanged, so no PC test.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-29; built, and tried by Josh 2026-12-30.**

### What was measured (Josh's PC, 2026-12-29)

10,037 made-up lookups in 365 daily files:

| Step | Time |
|---|---|
| Reading and splitting every file, the first time | 2.8 s |
| The same again | 0.15 s, of it 0.01 s splitting |
| The newest 100 lookups, files read before | 0.002 s |
| Asking every file's size and time | 0.005 s |
| A search through all of them | 0.002 s |

Opening the finished window with 10,000 lookups takes 0.9 s when it shows 100 of
them and 0.4 s when it shows 50 (2026-12-30). The 0.03 s first given here was
wrong: it timed a closed window, which builds nothing.

The first reading is slow because each file is opened for the first time, most
likely the antivirus check. So the window never waits for it (F1).

### Features

**F1. Earlier days** (`lookup/saved_lookups.py`, Qt-free)

- Reads `lookups_YYYY-MM-DD.txt` in the save folder and in the default one,
  where lookups go when the chosen folder is missing (SF3). Files are only read.
- It runs on a thread of its own, newest file first. The window opens with this
  run's lookups at once; earlier days arrive as they are read. A file is read
  again only when its size or time changed.
- An entry is a time, a text, a translation and an empty line. What does not fit
  that, after a user's own edit, is passed over, and the entries around it show.
- This run's lookups come from memory, whole and with their languages; from the
  files come only those older than the app's start. So none shows twice.
  Memory keeps 1,000 of a run in place of 100.
- The files do not say which language a text is in, so the speaker guesses from
  its letters (`speech/writing.py`), as it does with a paid translator.

**F2. The window** (`ui/lookup_history.py`)

- From top to bottom: a search box, a list of days and **Starred only**; the cards due and
  **Review**; the lookups under their dates (Today, Yesterday, then the date);
  the buttons.
- It shows 50 lookups, and **Show more** adds 50 (100 until it was measured).
- Search is over the text and the translation of every saved lookup, a moment
  (0.15 s) after the last key. Nothing found says so.
- The list of days has **All days**, Today, Yesterday and each other day with
  lookups; the search is then within that day (Josh, 2026-12-30). It is not there
  with **Starred only**, since a card is not one day's.
- **Starred only** lists the cards, also those whose daily file is gone, so any
  star can be taken away.
- With **Save lookups** off, the window is as it is today, but for the search box
  and the stars.

**F3. Stars** (`ui/star_button.py`; popup and window)

- A star shape, an outline when off and filled when on, so it is not told by
  color alone, with a name for screen readers. In the popup it sits beside
  **Copy** once there is a translation.
- With **Save lookups** off, a click says what a star needs: "A starred lookup is
  kept on this PC, so it needs Save lookups, which also adds each lookup to a
  daily file.", with **Turn on and star** and **Cancel**. Only that click turns
  it on.

**F4. Cards** (`lookup/cards.py`, Qt-free)

- A card holds the text, its translation, their languages, the day it was starred,
  its step and the day it is due. A private part the user hid is `[hidden]`.
- Two texts are the same card when they differ only in spaces and line breaks. A
  newer translation of it, such as into another language, takes the old one's
  place; its dates stay. A star taken away by a slip and given back before the
  app quits keeps its dates too.
- A new card is due the same day, so a first review can begin at once. **Got it**
  moves it on by 1, 3, 7, 14 and 30 days; the next **Got it** after those makes
  it learned. **Again** makes it due tomorrow, from the first step.
- Kept in `lookup_cards.json` beside the settings, written whole to a new file
  that then takes the old one's place, after every star and answer. The version
  before is kept as `lookup_cards.bak`. A damaged file is renamed, never deleted;
  the copy is used, and a notice says so.
- Uninstalling keeps it, as it keeps the settings. Resetting the settings does
  not touch it.

**F5. Review** (`ui/card_review.py`)

- In the same window, in the list's place, with **Back**. Up to 20 due cards, the
  longest overdue first.
- The card fills the window, in the subtitles' sizes: the text at 22 points in
  the middle, its translation at 17 below it; a long one at 14, scrolling past 7
  lines (Josh, 2026-12-30: it was small, in a corner).
- The text, its speaker and **Show translation** (Space). Then the translation, its
  speaker, **Again** (1) and **Got it** (2). "3 of 12" shows how far it is.
- **Again** puts the card at the end of this review, once, as practice: its date
  comes from the first answer. Closing the window or
  **Back** ends the review; the answers are already kept.
- At the end: how many were **Got it** and how many **Again**, and **Review** again
  while more are due.
- **Forget all cards**, under **Starred only**, asks first, with **Cancel** as the
  safe answer.

**F6. Words and logs**

- English, Simplified and Traditional Chinese, following the term list.
- The log gets how many files and lookups were read and the time, and that the
  cards file was damaged. Never a text, a search or an answer.

### Known limits

- After the save folder is changed, only the new folder's lookups and the default
  folder's show; the old files are still where they were.
- A French or Spanish text from an earlier day is read with an English voice; a
  starred one keeps its language.
- A lookup made before **Save lookups** was turned on is not in a daily file;
  starred, it still becomes a card.

### Order of work

1. F1 and F4, with their tests: files, dates, damage.
2. F2 and F3.
3. F5 and F6.
4. Guides, README, data flow, the no-trace scan; then Josh tries it.

### Checks

- Each URD success criterion, in the suite; the times on 10,000 made-up lookups.
- The schedule with a made-up clock, across a month's end, a year's end and a
  clock set back.
- The app closed by force while a card is written: the cards are the old ones or
  the new ones, never none.
- The no-trace scan: with saving off, no text on the disk after a click on a star
  and **Cancel**; with it on, only in the daily file and the cards; the hidden
  part in neither.
- Daily files byte for byte the same after opening, searching, starring and
  reviewing.
- Every new window and state in the check for English left in Chinese.

**Released in 0.5.0** (2026-12-30).

### Boundaries and targets

- **B1:** touched, not widened (see the URD). **B2-B6:** not touched; no new
  package or model.
- **Performance targets changed:** none. No PC test.
