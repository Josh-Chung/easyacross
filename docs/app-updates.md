# App updates: a new version in one click, and the way back

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-30. Auto-update was
left out of the first version (entry file B6), so it is designed here as its own
feature. It is meant for version 0.6.0, together with the
[review reminder](review-reminder.md): only an app that already has this feature can
update itself, so 0.6.0 is then the last version installed by hand.

## User requirements (URD)

**Status: written 2026-12-30, waiting for Josh's review.**

### The need

An update today takes many steps: hear about it, open GitHub, download the
installer, quit the app, run the installer, pass Windows' warning. Josh finds it "a
bit annoying", and his friends may never hear about a new version at all.

Josh's choices (2026-12-30):

- **One click:** the app checks by itself, and nothing is downloaded or installed
  until the user clicks. Not chosen: a notice only, with the work still by hand; and
  fully automatic, where the app changes without the user knowing and a bad release
  reaches everyone at once.
- **The app tells what the update is for.**
- **The user can choose the version,** an older one too, within three limits: back
  to 0.6.0 at most, a warning and a copy of the files first, and no offer of the
  version just left.

### Requirements

**Finding a new version**

1. Once a day at most, while it runs, the app asks GitHub which versions of
   EasyAcross are released.
2. When there is a newer one, one Windows notice says so: "EasyAcross 0.7.0 is
   ready." Clicking it opens the update window. One notice for each version, and
   none during a session: it waits until the session stops.
3. While a newer version waits, the tray menu has **Update to 0.7.0...**, which opens
   the same window.
4. A switch in Settings, **Tell me about new versions**, on by default. With it off,
   the app never asks GitHub by itself. **Check now** beside it asks at once.

**What the update is for**

5. The update window shows the new version, the version in use, the size of the
   download, and what is new, in the app's own language where the release has it.
   After several missed versions, it shows what is new in each.
6. Its buttons are **Update**, **Later** and **Skip this version**. A skipped version
   is not offered again; the next one is.

**Updating**

7. **Update** downloads the installer, with its progress and a **Cancel** button. The
   app stays usable meanwhile.
8. Before anything runs, the file's fingerprint (SHA-256) is compared with the one
   GitHub gives for that release. A file that does not match is deleted and never
   run.
9. Then the app closes, the installer runs without questions, and the app opens again
   in the new version, which says that it was updated.
10. An update never interrupts a session. While one runs, the button says that the
    update starts after Stop.
11. Settings, keys, speech models, cards and saved files stay, as in an update by
    hand.
12. If something fails (no internet, a full disk, an installer that stops), the user
    is told in plain words what happened and what to do, and still has a version that
    works.

**Choosing a version**

13. An **Updates** page in Settings shows the version in use and lists the released
    versions from 0.6.0 on, each with its date and what is new. The newest is marked,
    and so is the one in use.
14. A newer version from the list installs as above.
15. An older one shows a warning first: it may not understand what the newer version
    saved. The app copies the settings and the cards before it goes back, and says
    where the copy is.
16. After going back, the version just left is not offered again. The next newer one
    is.

### Privacy and safety

- The check is a plain request for a public page. It carries no text, no audio, no
  setting, no name and no number that identifies the user or the PC. GitHub sees the
  PC's internet address, as with any visit to its website.
- Updates come only from this project's own releases on GitHub, over an encrypted
  connection.
- The fingerprint shows that the file arrived whole and is the one GitHub holds. It
  cannot help if someone takes over the GitHub account itself: that needs two-factor
  login on the account, and signing the app would need a paid certificate, which stays
  left out.
- The text of a release is shown as text only: nothing in it can run, load a picture
  or open by itself.
- The copy of the cards holds the user's looked-up text. It stays on the PC beside
  the cards, there is one at most, and **Forget all cards...** deletes it too.

### Who and where

Josh and his friends, on Windows 10 (22H2) and Windows 11, for the installed app only,
with no admin rights. No account and no key. Everything in English, Simplified and
Traditional Chinese.

### Success criteria

- Against a made-up GitHub on the PC: a newer version gives one notice and the tray
  line; the same, an older or a skipped version gives none; the release that holds
  the test recording is never taken for a version. 0.10.0 counts as newer than 0.9.0.
- With the switch off, no request is made. With it on, one a day at most, also after
  restarts.
- The request holds nothing but the address and the app's name.
- A file with one changed byte, a download cut short and a full disk each end with the
  file deleted, nothing run, and the old version still working.
- In a clean Windows Sandbox: an update through the app ends with the new version
  open and everything kept; going back does the same, with the copy there.
- An update asked for during a session starts only after Stop, and no line is lost.
- Whether Windows' warning appears for an update made this way is tried on Josh's PC
  and told in the guide as it is.

### Open points (Claude's defaults; change any at review)

1. **The check is on from the start.** The guide and the Settings page say what it
   sends. Off by default would leave most friends without the notice.
2. **An update by hand still works,** and the guide keeps its steps, for a PC where
   Windows blocks the update.
3. **A failed daily check stays silent** and is tried again the next day. Only
   **Check now** and **Update** report a problem.
4. **A release can be withdrawn.** Deleting it on GitHub takes it off everyone's list;
   those who have it already keep it until they go back or a newer one comes.
5. **Every release gets one more check:** the version before it opens the files the
   new one has saved, so that going back is tested and not only promised.
6. **GitHub may be slow or blocked** in some places. The app then works as before,
   without news of updates.

### Left out

Installing without a click, small updates that download only what changed, test
versions for a few people, versions older than 0.6.0, updating from anywhere but GitHub,
and signing the app.
