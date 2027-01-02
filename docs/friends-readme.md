# EasyAcross: a guide for friends

中文版: [friends-readme.zh-CN.md](friends-readme.zh-CN.md)

**Was Realtime Subtitles.** The app has a new name since version 0.3.0. If you
have the old one, see [Updating](#10-updating-and-uninstalling): you keep
everything.

EasyAcross shows live subtitles for everything your PC plays and
everything your microphone hears: each line in the language it was spoken,
with its translation beneath it. It hears English and Chinese, also mixed in
one sentence, and 14 more languages (section 4). It also translates text you select in any program (section 9).

You need Windows 10 (22H2) or Windows 11, 64-bit, and an internet connection
for translation and for downloading speech models. The app is free;
translation uses your own key (section 5).

Each task below fits on one screen:

1. [Install](#1-install)
2. [First start: the speech model](#2-first-start-the-speech-model)
3. [Choose your microphone](#3-choose-your-microphone)
4. [Start and stop subtitles](#4-start-and-stop-subtitles)
5. [Translation: the free Microsoft key](#5-translation-the-free-microsoft-key)
6. [Paid AI translation, and where you live](#6-paid-ai-translation-and-where-you-live)
7. [Test my PC](#7-test-my-pc)
8. [Saving transcripts and audio](#8-saving-transcripts-and-audio)
9. [Look up selected text](#9-look-up-selected-text)
10. [Updating and uninstalling](#10-updating-and-uninstalling)

---

## 1. Install

1. Download `EasyAcross-Setup-<version>.exe` from the project's
   [Releases page](https://github.com/Josh-Chung/easyacross/releases),
   or use the copy the person who shared the app gave you. If your browser
   says the file is not commonly downloaded, choose to keep it.
2. Double-click the file. Windows shows **"Windows protected your PC"**,
   because the installer is not signed (code signing is left out of
   version 1). Click **More info**, then **Run anyway**. Do this only for a
   file from a source you trust.
3. The installer needs no administrator rights: it installs for you alone,
   into your own folder (`%LOCALAPPDATA%\Programs\EasyAcross`), and
   adds **EasyAcross** to the Start menu.
4. At the end, leave **Launch EasyAcross** ticked and click
   **Finish**.

**Is this the real EasyAcross?** Nothing on your PC can tell you this when you run
an installer yourself, not even an EasyAcross that is already installed. So:

- Download it only from
  [github.com/Josh-Chung/easyacross/releases](https://github.com/Josh-Chung/easyacross/releases),
  not from a link in a chat or an email.
- To check a copy that someone gave you, open PowerShell, type `Get-FileHash`, a
  space, and the file's path in quotes. The long value it shows must be the same as
  the **SHA-256** at the end of that version's notes on the Releases page. Capital
  and small letters do not matter. If it is different, do not run the file.
- From version 0.6.0 on, update inside the app (section 10). It checks each new
  version's signature for you.

**If Windows blocks it and shows no Run anyway:** that is Smart App Control,
found on some newly installed Windows 11 PCs. It blocks unsigned apps unless
Microsoft's service already trusts them, and it has no way to allow a single
app (Microsoft's [Smart App Control FAQ](https://support.microsoft.com/en-us/windows/smart-app-control-frequently-asked-questions-285ea03d-fa88-4d56-882e-6698afdb7003) and
[App & browser control](https://support.microsoft.com/en-us/windows/security/windows-security/app-browser-control-in-the-windows-security-app)
pages, read 2026-12-13). To see whether it is on, open **Windows Security**,
then **App & browser control**, then **Smart App Control settings**. It
shows **On**, **Evaluation mode** (which blocks nothing) or **Off**. While it
is on, the app cannot be installed on that PC. Turning it off is your choice,
and it lowers your PC's protection. Microsoft's pages disagree on whether it
can be turned back on without resetting Windows, so be ready for it to stay
off.

---

## 2. First start: the speech model

Speech is recognized on your PC, so what you hear and say never leaves it.
That needs a speech model, downloaded once: about 134 MB for English and
Chinese. Choosing another language later asks before it downloads that
language's model, once:

| Spoken language | Download |
|---|---|
| Japanese, Korean | 240 MB |
| French, German, Spanish, Italian, Portuguese, Dutch, Russian, Ukrainian | 488 MB |
| English alone, Arabic, Hindi, Turkish, Vietnamese, Detect automatically | 682 MB |

1. On the first start, a window names the model, its size, where it comes
   from and where it goes. Nothing is downloaded until you click
   **Download**.
2. A bar shows the progress. **Cancel** stops it; what arrived is kept, and
   the next **Download** continues from there.
3. Every file is checked against its checksum. A file that does not match
   is deleted and named; click **Retry**.

The model goes to `%LOCALAPPDATA%\RealtimeSubtitles\models`. To keep it on
another drive, click **Browse...** in that window, or later in
**Settings...**, **Languages**; the app copies the model there for you. Pick
a drive inside the PC: from a slow USB drive the model can take minutes to
load. Uninstalling removes the models, wherever you keep it.

**Where the app lives:** its icon sits in the taskbar's notification area,
near the clock (it may hide behind the **^** arrow). Right-click the icon
for every control. **Hide**, in the top right corner of the subtitle window,
hides the window; the app keeps running, and so does a session. To bring the
window back, click the icon, press **Ctrl+Alt+H**, or open EasyAcross again: it
never runs twice.

**Start with Windows:** in **Settings...**, **General**, turn on **Start EasyAcross
when Windows starts** (off by default). When you sign in, only the tray icon
appears: no window opens, no session starts, and nothing is listened to. It
uses about 300 MB of memory while it waits. You can also turn it off in
Windows' own list of startup apps.

---

## 3. Choose your microphone

Right-click the tray icon, then **Settings...**, then the **Sources** page.

- **Device:** pick your microphone by name, or **Windows default**. Plugged
  one in just now? Click **Refresh**. A chosen microphone that is unplugged
  stays chosen and shows "(not connected)"; the app never swaps in another.
- **Input:** shown only for an audio interface with more than one input
  (a Focusrite Scarlett 2i2, for example). Pick the input your microphone is
  plugged into: **Input 1** or **Input 2**. **Both, mixed** halves the voice
  and adds the other input's noise.
- **Level:** speak to see your level. Too quiet or too loud? Turn the gain
  knob on the interface, or use Windows Sound settings. The app only
  listens: it never changes a volume, a sample rate or your default devices.

Use headphones if you can: with speakers, the microphone hears the PC audio
again, so a line can show twice. The app drops most of these echoes.

A change made while subtitles run applies from the next session.

---

## 4. Start and stop subtitles

- **Start:** right-click the tray icon, then **Start session**, or press
  **Ctrl+Alt+S**. The subtitle window shows each original line with its
  translation line beneath it, scrolling up.
- **Stop:** **Stop session**, or **Ctrl+Alt+S** again.
- **Show or hide the window:** **Ctrl+Alt+H**, or **Show subtitle window**
  in the tray menu; **Hide** at the window's top right hides it. A session goes
  on while the window is hidden.
- **Microphone on or off:** **Ctrl+Alt+M**, which works even while the
  window is locked or hidden.
- **Move and resize:** drag the window, or drag its edges. **Lock window**
  in the tray menu makes clicks pass through it; **Reset position** brings
  it back to its starting place.
- **Two sources:** **PC audio** (everything the PC plays) and
  **Microphone** each have a switch in the tray menu, and a button on the
  window -- **PC** and **Mic**, beside Start and Stop while the window is
  unlocked. Either can be switched off or on during a session; the other
  keeps running. A source that is off shows "PC audio off" or "Mic off" at
  the window's top right.
- **When other people talk near you:** turn on **Hold to talk**, in the tray
  menu or in **Settings...**, **Sources**, and turn the microphone off. Now it
  hears you only while you hold **Right Ctrl**; the window says "Hearing you".
  With the microphone on, the key does nothing. You can choose another key
  under **Sources**. To catch your first word the microphone stays open during
  a session, so Windows shows it as in use; what it hears while the key is up
  is dropped at once.
  - **With Zoom:** choose **F8** as the key. Muted in Zoom, hold **F8** and
    **Space** together: Zoom and the subtitles both hear you. With Right Ctrl,
    Zoom stays muted.
  - **In a program run as administrator,** such as Task Manager, Windows hides
    the key. Press **Ctrl+Alt+M** there to turn the microphone on.
- **If you forget the microphone:** in **Settings...**, **Sources**, **Turn
  off by itself** turns it off after 5, 10 or 30 minutes without words. A
  message tells you, and **Turn on** brings it back. What you say while it is
  off is not shown or saved, so this is **Never** at first. It cannot tell
  voices apart: other people's words keep the microphone on too.

**Languages:** the button with an arrow on the window, such as
**→ English**, chooses them, also during a session. **Settings...**,
**Languages** has the same choices, and a second language.

- **PC audio** and **Microphone:** the language each one speaks. **English and
  Chinese** hears both together. **Detect automatically** finds the language
  by itself, but choosing it is more accurate; when the app is sure, it asks
  whether to switch.
- **Translate into:** your language, one of 154. At first it is Windows'
  own. A line already in it goes into the **Second language**, or gets no
  translation when that is **Off**.
- **Two languages at once:** a pair such as French and Japanese can load two
  large models, up to 2 GB of memory. A **Lighter** button then shows: one
  model hears both, with less memory and more mistakes. On a PC with 8 GB of
  memory or less it is on by itself. It does not help a slow processor;
  turning one source off does.
- Do the two sources speak different languages? Use headphones, or the
  microphone writes nonsense from the loudspeakers.

More in **Settings...**: the hotkeys and "Start a session when the app
opens" (**General**), the window's look (**Subtitles**).

**Changed too much?** **Restore defaults** at the end of each Settings page
puts that page back. **Reset all settings...**, on **General**, puts back
every page and the subtitle window's place and size. Both show what will
change and ask first. Your keys, presets, saved files and speech models stay.

**Presets:** set the app up for what you watch, such as a French film, then
open **Settings...**, **Presets**, give it a name and click **Save as
preset**. Later, **Presets** on the subtitle window or in the tray menu brings
those languages, sources and that look back in one click. (In a narrow window,
it is in the language button's menu.) Tried a few and miss what you had? Pick
**Back to previous settings** in the same list, before you close the app.

**The app's own language:** the app's menus, settings and notices follow Windows' display
language -- English, Simplified Chinese or Traditional Chinese, and English
for any other. To pick one yourself: **Settings...**, **General**,
**Interface language**, then **Restart now**.

---

## 5. Translation: the free Microsoft key

Translation needs your own key. Microsoft Translator's free tier gives
2 million characters a month (Microsoft's
[pricing page](https://azure.microsoft.com/en-us/pricing/details/translator/),
read 2026-12-10). Without a key, the original lines still show, with no
translation line.

**Get a free key** (Microsoft's page
[Create a Translator resource](https://learn.microsoft.com/en-us/azure/ai-services/translator/create-translator-resource),
updated 2026-11-24, read 2026-12-12):

1. You need an Azure account; sign in to the Azure portal.
2. Create a **Translator** resource. Fill in the subscription, a resource
   group (a new one with any name is fine), **Region: Global**, a name of
   your choice (Azure asks for one no one else uses), and **Pricing tier:
   Free F0**. Each subscription can have only one free resource.
3. Open the resource, then **Keys and Endpoint** (under Resource
   Management), and copy a key.

**Put it in the app:** **Settings...**, then **Translation**.

1. **Provider:** Microsoft Translator.
2. **New key:** paste it, then click **Keep key**. It is kept in Windows
   Credential Manager, shown masked, and never written to a file.
3. **Region:** leave it empty for a Global resource.
4. Click **Test**: it sends two fixed test lines (never your speech) and
   shows the replies.

If a session was already running, press **Stop**, then **Start**: a session looks
for its key only when it starts.

The **Usage this month** line counts what was sent. At 90% the app warns
you. At the limit, translation pauses with a notice until the next month,
while the original lines continue. The app never switches to a paid
provider by itself: the tray menu offers **Switch translator...**, which
shows the estimated cost, and only your click switches.

---

## 6. Paid AI translation, and where you live

Instead of Microsoft, you can choose **Claude**, **OpenAI (GPT)**,
**xAI (Grok)**, **DeepSeek**, or **Custom (OpenAI-compatible)** in
**Settings...**, **Translation**.

- **Your own key, your own bill.** Create a key on the provider's own
  website, then paste it in **New key** and click **Keep key**. The provider
  bills you. The page shows each provider's estimated cost an hour, at the
  prices listed when this version was built (check the provider's current
  price), and this month's usage.
- **Claude with no key:** works only after you sign in with Anthropic's
  `ant` command-line tool (`ant auth login`), which uses a Claude Console
  account. That is separate from a claude.ai subscription. A key is the
  simpler path.
- **What is sent:** only the text of each finished sentence. Audio never
  leaves your PC.

**Where you live matters.** Providers serve different countries and
regions. Before you enter a key, check your provider's current list. What
the providers' own pages said on 2026-12-12:

- **Claude (Anthropic) and OpenAI:** their lists of supported countries and
  regions include Taiwan, and do not include mainland China, Hong Kong or
  Macau ([Anthropic](https://www.anthropic.com/supported-countries),
  [OpenAI](https://developers.openai.com/api/docs/supported-countries)).
- **Microsoft:** Azure in China is a separate cloud, operated by 21Vianet,
  and its accounts need a Chinese company
  ([Microsoft](https://learn.microsoft.com/en-us/azure/ai-services/translator/sovereign-clouds)).
  This app uses Microsoft's global service only. Whether that service
  answers from mainland China was not checked.
- **DeepSeek and xAI:** not checked; see their own pages.

---

## 7. Test my PC

Test my PC checks whether your PC keeps up with live subtitles.

1. Stop any session, then right-click the tray icon and choose
   **Test my PC**. Under **Languages to test**, pick **English and Chinese**,
   or **My languages**, the ones you chose. Click **Start**.
2. It plays a public test slice (six minutes of people talking in English
   and Chinese; 12 MB, downloaded the first time) through the speech model
   on both sources at once, for 10 minutes. If that is too slow, it tries
   1 thread, then one source, up to 30 minutes in all. With your own
   languages, a PC short of memory gets one more run, with one lighter model.
   No microphone or
   speaker is opened. Use the PC as you usually do, plugged in.
3. It ends with a recommendation and a button that applies it, for example
   **Use 1 thread**, or **Turn off PC audio**. **Cancel** stops the test and
   changes nothing.

The results are numbers only (speed, lag, processor, memory and, for
English and Chinese, accuracy),
kept in `%LOCALAPPDATA%\RealtimeSubtitles\pc-test`. They are about your PC
alone.

---

## 8. Saving transcripts and audio

Nothing from speech is saved unless you turn saving on. Both switches are
in the tray menu, and in **Settings...**, **Saving**:

- **Save transcript:** the session's lines as plain text (.txt), subtitles
  (.srt), or both.
- **Save audio (MP3):** the session's audio, both sources mixed. While a
  session records, the window shows a red **REC** dot.
- **Audio quality:** how the saved audio sounds, in **Settings...**,
  **Saving**. **Speech** is clear for voices and small, about 15 MB an hour.
  **Films** (about 58 MB) and **Music** (about 86 MB) keep the full sound in
  stereo, with your microphone in the middle. The subtitles are the same with
  each. A change during a session applies from the next one.

**Ask first.** Recording other people can need their consent where you
live.

**Where files go:** the save folder, `Documents\EasyAcross` unless
you choose another, or `Documents\Realtime Subtitles` if you had the app before
version 0.3.0 (**Settings...**, **Saving**, **Browse...**). The tray's
**Open save folder** opens it; saved lookups go there too (section 9). A
session's files are named by its start time, such as `2026-12-13_20-15.txt`
with the `.srt` and `.mp3` beside it, and a file is never overwritten. If the folder is inside OneDrive, the app
warns you, because OneDrive uploads what is saved there; pick a local folder
to keep your files on this PC.

A switch turned on during a session applies from the next session; a switch
turned off stops saving at once.

---

## 9. Look up selected text

Select text in any program -- a web page, a chat, a document or a PDF --
and press **Ctrl+Alt+T**. A popup by the mouse pointer shows the text and,
under it, its translation ("..." until it arrives). **Copy** copies the
translation; the list beside it translates the same text into another
language, and keeps that choice for next time; **Esc** or a click anywhere else closes the popup.

- It works with or without a session, and while the subtitle window is
  hidden or locked. To change the hotkey: **Settings...**, **General**.
- It uses the translator you chose (sections 5 and 6) and counts toward
  its quota. When the free limit is reached, the popup says translation is
  paused and offers **Switch translator...**; the app never switches to a
  paid one by itself.
- **What is sent:** only the text you selected, when you press the hotkey.
  Text that looks private -- a key, a card number, an ID number, a
  password -- is not sent until you choose **Hide them and send the rest**,
  **Send anyway** or **Cancel**; a hidden part never leaves your PC. Over
  2,000 characters, the popup asks first, with the estimated cost on a paid
  translator.

**Programs that keep their selection to themselves,** such as WeChat and
Telegram. The popup asks each time whether to read the text by copying:
**Read it by copying** (this once), **Read it from the screen** (you draw a
box, and the clipboard is not used), **Always read it by copying**, or
**Don't copy**. Copying means:

- The text is on the clipboard for a moment, where programs that watch the
  clipboard can see it; then your clipboard is put back.
- The copy is removed from clipboard history (**Win+V**). If your clipboard
  history syncs to your other devices, the copy may reach them before it is
  removed.
- When clipboard history is full (25 entries), a copy may push out its
  oldest unpinned entry, and the popup tells you. Pin the entries you want
  to keep in **Win+V**.

The app never copies in a terminal, VS Code, Kindle (which copies only with
its own Copy button) or a program run as administrator. **Settings...**,
**General** changes the choice: **Ask first**, **Yes** or **No**.

**Text you cannot select** -- a Kindle page, code in VS Code, a picture in a
chat: press **Ctrl+Alt+R**, or click **Look up from the screen** in the tray
menu. Use it too when a lookup says "No selected text was found". The screen freezes and darkens. Drag a box around the text and let go;
the popup shows the text and its translation. **Esc** or a right-click cancels.

- The first time, the app offers a small download (23 MB, once). Then press
  the hotkey again.
- The text is read on your PC. The picture never leaves it and is never
  saved; only the text is sent, after the same check for private parts.
- The popup opens beside your box, where there is room. A long text scrolls.
- **Edit** in the popup corrects a misread letter: change the text, then click
  **Translate** or press **Ctrl+Enter**.
- It reads printed English and Chinese; handwriting is not supported. "No text
  was found there" over a window that is not empty means that program hides its
  window from other programs.

**Hear it:** click the speaker button beside the text or its translation, in
the popup or in **Lookups...**. Three dots on the button mean the sound is on its
way. Click it again to stop. **Slow** reads more
slowly, and the app remembers it.

- The voices are Windows' own, on your PC: the text goes nowhere for this, and
  the sound is never saved.
- **A more natural English voice:** the first time English is read, the app asks
  whether to download one (360 MB, once). It runs on your PC and uses about
  600 MB of memory while it reads. A sentence with a word it does not know is
  read by Windows' voice. **Settings...**, **General** turns it on or off, and
  downloads or deletes it.
- **A crossed-out speaker** means Windows has no voice for that language. Add
  one in Windows **Settings**, **Time & language**, **Speech**, if Windows
  offers it; it works at your next lookup.
- **During a session,** the voice never becomes a subtitle. Your microphone
  pauses while it reads, and so does PC audio on Windows 10 or with surround
  sound; the subtitle window says so.
- With a paid translator, the app guesses the text's language from its
  letters, so a French text gets an English voice.

**Your lookups:** **Lookups...** in the tray menu lists this run's lookups,
newest first, each with **Copy**, and a search box finds any part of a text or
its translation. They are kept in memory only: quitting the app or **Clear**
forgets them; **Undo** brings cleared ones back until you close the window.
To keep them, turn on **Save lookups** (tray menu, or
**Settings...**, **Saving**; off by default): each lookup is added to that
day's `lookups_YYYY-MM-DD.txt` in the save folder -- its time, the text and its
translation, with a private part you hid saved as `[hidden]`. The window then
shows your earlier days too, under their dates; the list beside the search box
shows one day. The app never changes or
deletes these files; if you delete one, that day leaves the list.

**Learn your lookups:** click the star beside a lookup, in the popup or in
**Lookups...**, and it becomes a card to learn. This needs **Save lookups**;
if it is off, the app asks first.

- **Lookups...** shows how many cards are due today. **Review** shows a text:
  try to remember what it means, click **Show translation** (or press Space),
  then **Again** (1) or **Got it** (2).
- A card you know comes back after 1, 3, 7, 14 and 30 days; after that it is
  learned. **Again** shows it once more in the same review, and starts from 1
  day.
- A review has 20 cards at most. You can stop at any time: your answers are
  kept.
- Once a day, from 12:00 noon on, a Windows notice says how many cards are due;
  click it to review. It comes only when cards are due, and waits while a session
  runs. **Settings...**, **General** changes the hour or turns it off. It can come
  only while the app runs, so consider **Start EasyAcross when Windows starts**
  (section 2). The tray menu shows **Review** and the number all day.
- **Starred only** lists your cards. Click a star again to take it away;
  **Forget all cards...** deletes them all.
- The cards stay on your PC, in one file beside your settings.

**Lookups only:** click **Hide** on the subtitle window. The app waits in the tray
for your lookups; no session is needed. When you open the app yourself, the
window shows again; when Windows starts it, only the tray icon does.

---

## 10. Updating and uninstalling

**Updating:** once a day the app asks GitHub whether there is a new version. If
there is, a Windows notice says so, and the tray menu has **Update to ...**. The
window shows what is new:

- **Update** downloads the new version and checks that it is the released one. The
  app then closes, updates itself and opens again. During a session, it waits until
  you press **Stop**. Your settings, keys, cards and saved files stay.
- **Later** closes the window; **Skip this version** waits for the next one.

If an update does not work, the version you had opens again and says so.

**Another version:** **Settings...**, **Updates** lists the versions from 0.6.0 on,
with what is new in each. If a new one has a problem on your PC, choose an older one
and click **Go back...**. An older version may not understand everything the newer
one saved, so the app first copies your settings, presets and cards into the folder
`before-going-back` in `%APPDATA%\RealtimeSubtitles`.

**What the check sends:** nothing about you. GitHub sees your internet address, as
any website does. To turn it off, untick **Tell me about new versions** on the same
page; **Check now** still works.

**Updating by hand** always works too: quit the app (tray menu, **Quit**), download
the new installer and run it, with the same **More info**, **Run anyway** steps. Do
this when your version is older than 0.6.0, when Windows blocks the update, or when the
app does not open after the PC lost power in the middle of an update.

**"This version is not signed with a key this app knows":** do not install it. Ask
the person who gave you EasyAcross first.

**From Realtime Subtitles (0.1.0 or 0.2.0):** run the new installer in the same
way. It puts EasyAcross in the old app's place, and your settings, keys, speech
models and saved files stay where they are. Three things look different:

- If you had pinned the old app to the taskbar, unpin it and pin EasyAcross.
- Windows may hide the tray icon again: click the small arrow by the clock and
  drag the icon out.
- A few folders keep the old name, such as `%APPDATA%\RealtimeSubtitles` with
  your settings, and the program's own folder. Leave them: the app uses them.

**From version 0.1.0:** the speech model for English and Chinese is a new,
smaller one, so the app asks to download it once (about 134 MB). The old one
(about 615 MB) is no longer used; the download window shows where it is, and
you can delete that folder.

**Uninstalling:** Windows Settings, **Apps**, then **EasyAcross**,
then **Uninstall**. It removes the program, its entry in Windows' startup apps,
the speech models and the test slice. It keeps your save folder, your settings and
Test my PC's results:
they are yours to delete. Your keys also stay in Windows Credential Manager;
to remove one, click **Forget key** in **Settings...**, **Translation**
before you uninstall.
