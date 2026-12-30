# App updates: a new version in one click, and the way back

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2026-12-30. Auto-update was
left out of the first version (entry file B6), so it is designed here as its own
feature. It is meant for version 0.6.0, together with the
[review reminder](review-reminder.md): only an app that already has this feature can
update itself, so 0.6.0 is then the last version installed by hand.

## User requirements (URD)

**Status: confirmed by Josh, 2026-12-30.** The signature (requirement 8 and Privacy
and safety) was added the same day, after he asked to use his YubiKey, and confirmed
with the PRD.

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
2. When there is a newer one, one Windows notice says so: "A new version is
   available: EasyAcross 0.7.0." Clicking it opens the update window. One notice for
   each version, and none during a session: it waits until the session stops.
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
   GitHub gives for that release, and the project's own signature is checked. A file
   that fails either is deleted and never run.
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
- The fingerprint shows that the file arrived whole and is the one GitHub holds. The
  signature shows that Josh released it: its key is in his YubiKey and cannot be
  copied out, so whoever takes over the GitHub account still cannot make the app
  install anything.
- This signature is for the app only. Windows does not know it: signing for Windows
  needs a paid certificate, which stays left out.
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
- A file with no signature, another key's, or the signature of another version is
  refused.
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
and signing the app for Windows.

## Product requirements (PRD)

**Status: confirmed by Josh, 2026-12-30.**

### What was measured (Josh's PC, 2026-12-30)

| Question | Answer |
|---|---|
| What does GitHub tell without an account? | Every release with its notes, and each file's size and SHA-256, in one request; 60 requests an hour from one internet address. The app needs one a day |
| Can the app check a signature without a new package? | Yes, with Windows' own [BCryptVerifySignature](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptverifysignature): 0.8 ms. Another version, one changed bit, a short and an empty signature were all refused |
| What does an ordinary silent installer leave when it fails halfway? | A mix: some files new, some old (a small made-up installer, its last file blocked) |
| And when the old files are moved aside first? | They come back. Moving them also shows that the app is still in use before anything changes (0.7 s, instead of 31 s of trying), and leaves no file of the other version behind |
| Can the installer wait for the app to close? | Yes, by the named event the one-copy rule already uses |
| How much is it? | 86 MB to download, 222 MB installed, twice that for a moment; the fingerprint takes 0.2 s |

### Where the trust comes from

Considered: GitHub's fingerprint alone; the same with a project signature; WinSparkle,
an update library; winget, Microsoft's store of packages. A blind second opinion chose
the fingerprint alone, but called it close: a key on the PC that also holds the GitHub
login adds little, and a lost key strands everyone. Josh then asked to keep the key in
his YubiKey, which answers the first reason. The second is answered by F9.
WinSparkle brings a library, a feed and a key and has no way back to an older version;
winget needs Microsoft's check for every release.

### Features

**F1. The list of versions** (`updates/releases.py`, Qt-free)

- One request to GitHub's public list of releases. A version is a release tagged
  `v` and three numbers, from 0.6.0 on, not a draft or a test release, that holds
  the installer and its signature under their exact names, with a size and a
  fingerprint. Anything else is left out, the test recording's release too.
- Versions are compared as numbers. An answer over 4 MB or in another form counts as
  a failed check.
- The app learns its own version from the build; run from source, it has no updates.

**F2. When to check and to tell** (`updates/when.py`, Qt-free; `app/updates.py`)

- One minute after the start, then looked at once an hour: another day than the last
  check's, and the switch on. The check runs on its own thread.
- One notice for each new version, never during a session. Not for a skipped version,
  nor for the one the user went back from or an older one than that.
- What it has to remember is in `updates.json` beside the settings: the day of the last
  check, and the versions told, skipped, left and being installed. GitHub's last answer is
  kept beside it, so that a restart on the same day still shows what waits.

**F3. The signature** (`updates/signature.py`)

- Beside each installer the release holds a small signature file. It signs a short text
  with the app's name, the version, the installer's size and its SHA-256, so a real
  signature cannot be used for another version or file.
- ECDSA with the curve P-256, which every YubiKey 5 can do
  ([Yubico](https://docs.yubico.com/hardware/yubikey/yk-tech-manual/yk5-apps-piv.html),
  read 2026-12-30). The app holds a list of public keys, one at first.

**F4. The download** (`infra/pinned.py`, as for the speech models)

- Into the app's data folder, resumed after a cut, with progress and **Cancel**. The
  signature is checked first, then size and fingerprint; and all again just before
  the start, since an update may wait for Stop. Free disk space is checked first.
- The file is deleted after the update.

**F5. The installation** (`packaging/realtime_subtitles.iss`, `app/main.py`)

- The app closes as for **Restart now** and starts the installer with a switch of its
  own. The installer shows its progress window and asks nothing.
- With that switch it waits up to 30 seconds for the app to close, moves every program
  file aside, and installs. When it fails, it puts them back. Either way it opens
  the app again.
- If Windows does not let the installer start, the app opens again and says so.
- The app compares its version with the one it wanted: "EasyAcross was updated to
  0.7.0.", or that the update failed, what to do, and that the old version still works.
- Every installer from 0.6.0 on must keep this switch: going back runs the old one.
- A PC that loses power in the middle can be left without a working app. The installer
  by hand repairs it, and the guide says so; so does the next update, if the app opens.

**F6. The update window** (`ui/update_window.py`)

- The new version, the one in use, the size, what is new, **Update**, **Later**, **Skip
  this version**. During a session, "Starts after you press Stop."
- What is new is the part of the release notes under "What's new", or its Chinese part
  for both Chinese interfaces. A release without that part shows a link to its page.
  Shown as text: no pictures, and only links to this project's pages open.

**F7. Settings, Updates** (`ui/settings_updates.py`)

- The state first, as the page's heading: **Update available: 0.7.0** or **You have the
  newest version**, with the version in use and the time of the check. The one button that
  acts on it, **Update to 0.7.0...**, is right below, in the accent color.
- Then **Tell me about new versions**, and the list of versions with their dates and what
  is new, each with **Install...** or **Go back...**. It opens on the version in use.
- A new row in the Settings Contract. **Reset all settings...** puts the switch back.

**F8. Going back**

- The window's heading is **Go back to 0.6.0**. Four labeled lines say what may not work,
  what stays, what is copied first and where, and how to return. On the click, the
  settings, presets and cards are copied into `before-going-back` beside them, over an
  earlier copy.
- **Forget all cards...** deletes the cards in the copy too.

**F9. Releasing** (`packaging/sign_release.py`)

- Once: a key is made in the YubiKey's signature slot (9c), with the PIN and a touch
  needed for each use. The private key never leaves it. The public key goes in the app.
- Each release: Josh types the PIN and touches the key; the script checks the result
  with the app's own check. The release is a draft until both files are there.
- **If the YubiKey is lost or breaks** (Josh has one, 2026-12-30): a new key, and
  everyone installs one version by hand. Josh tells them himself: the older apps refuse
  that version with "This version is not signed with a key this app knows. Ask the
  person who gave you EasyAcross before you install it." They never advise to install
  it by hand, since a thief of the GitHub account could use the same words.
- **If it may be in someone else's hands,** the next version drops the old public key.
  Going back in one click then reaches only the versions signed with the new one.
- **If the old key still works,** a release signed with it can add the new one: nobody
  installs by hand. A second YubiKey is added the same way.
- The releases themselves are locked against later changes, if GitHub's setting for it
  does what its documentation says; Josh turns it on.

### Order of work

1. F3 and F9 with Josh's YubiKey: make the key, sign a file, check it in the app.
2. F5 in the Sandbox: success, a failure halfway, and going back.
3. F1, F2 and F4.
4. F6, F7 and F8.
5. Guides, README, requirements and the release steps; then Josh tries it.
6. Version 0.6.0, after his yes.

### Checks

- Each URD success criterion, in the suite, against a made-up GitHub on the PC and
  with a made-up key. No test reaches the real GitHub or needs the YubiKey.
- The network scan: one more address, only GitHub's, and only with the switch on, on
  **Check now**, or on **Update**.
- In the clean Sandbox: an update and going back through the app's own steps, a
  blocked file, and an installer stopped halfway.
- Every release from now on: the version before it opens the settings and cards the
  new one wrote.
- On Josh's PC: one real update between two test builds, to see what Windows says.
- The three interface languages, as for every window.

### Results (2026-12-30)

**Released in 0.6.0** (2026-12-30), signed with Josh's YubiKey. The release is immutable on
GitHub: its files can no longer change.

- **The installer** (`packaging/self_update_gate.py`, clean Windows Sandbox): all eight
  rounds as expected: installed, updated, gone back, a file that could not be written, an
  app that never closed, an update after an installer killed halfway, the repair by hand
  after one, and uninstalled. The app was whole and open after each, with nothing left
  behind. Earlier runs found three faults in recovering from a killed installer; all three
  are fixed.
- **The whole chain** (clean Sandbox, two test builds with a made-up key and a made-up
  GitHub on the PC itself): the app listed, downloaded, checked and installed 0.6.2 over
  0.6.1, then went back. About 37 s each, from opening the old version to the other one
  installed. Settings stayed, and the copy was made before going back. Only the list, the
  signature and the installer were asked for.
- **On Josh's PC**, the same two test builds over his installed 0.5.0: updated and gone back,
  the app opened again by itself both times and said so, and Windows showed no warning. He
  found two places unclear in their design, not their words: the answer after **Check now**
  looked like help text, far from its button, and going back was one block of text. Both
  were redesigned as in F7 and F8.

### Boundaries and targets

- **B1:** not crossed. The check sends no text, audio or setting, and nothing that
  identifies the user. **B6:** auto-update is built here as its own feature.
- **B5:** no new package or model in the app. The tool that makes the key is recorded
  before it is used.
- **Performance targets changed:** none. No PC test.
