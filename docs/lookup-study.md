# Lookup study: keep your lookups, find them, learn them

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-29. Josh asked
for a lookup history kept from day to day
([selection-translation.md](selection-translation.md) left it for later), then
chose the widest of three forms: look back, search, and study.

## User requirements (URD)

**Status: waiting for Josh's review.**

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
12. The app never reminds: no notice, no sound. The number is there when the
    window is opened.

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
