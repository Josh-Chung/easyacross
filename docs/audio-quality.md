# Audio quality

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-01. Josh put it
on the waiting list on 2026-12-11.

## User requirements (URD)

**Status: confirmed by Josh, 2027-01-01.**

### The need

A saved audio file holds the sound the speech recognizer hears: mono, with
nothing above about 8 kHz. Speech is clear, but films and music sound dull and
flat. The user wants to hear them again as they were.

Josh's choices (2027-01-01): both speech and full sound, and both sizes of full
sound, so three choices.

### What the user gets

In **Settings...**, **Saving**, under **Save audio (MP3)**, **Audio quality**:

| Choice | Sound | Size |
|---|---|---|
| **Speech (32 kbps, mono)**, the default | As today | About 15 MB an hour |
| **Films (128 kbps, stereo)** | Full sound | About 58 MB an hour |
| **Music (192 kbps, stereo)** | Full sound | About 86 MB an hour |

- Each choice shows its kbps and mono or stereo, for those who know the words
  (Josh, 2027-01-01), and its size, for everyone.
- Still one MP3 for each session, with both sources mixed. With Films and Music
  the microphone is in full quality too, in the middle of the stereo sound.
- A change during a session applies from the next session, and the setting says
  so: one file keeps one quality.
- Saving audio stays off by default. Someone who changes nothing gets the same
  file as today.

### What must stay true

- **Subtitles do not change:** the recognizer hears the same sound as today, in
  every quality.
- **What is left out stays out:** the app's own voice, and a microphone that is
  off or waiting for its key, are in no file, in any quality.
- **The time still fits:** the sound lines up with the SRT file, as today.
- **Nothing is lost:** a crash loses at most the last 2 seconds; a slow disk, a
  full disk, a lost folder and a changed device are handled as today.

### Success

- A known sound comes back from each file: in Films and Music a high tone that
  Speech leaves out, and left and right each on their own side.
- Each file has the size in the table.
- On Josh's PC, with both sources on, the performance targets still pass with
  Music chosen.
- Josh hears the difference between Speech and Music, and no clicks or gaps.

### Who and where

Josh and friends, on Windows 10 or 11. If a PC is too slow for the extra work,
subtitles come first.

### Limits to tell the user

- A file is never better than what was playing: a phone call stays a phone call.
- Sound with more than two channels, such as 5.1, is saved as stereo.

### Boundaries

None is touched. The file stays on the PC and is written only while audio saving
is on (B1). Devices are opened as today, at their own format (B3). The
performance targets stay.

### Out of scope

Other file types (WAV, FLAC), a file for each source, and changing the quality
of a file already saved.

## Product requirements (PRD)

**Status: confirmed by Josh, 2027-01-01; built; checked by Josh, 2027-01-02.**

Path A (build), on `feat/audio-quality`.

### The design

**Two copies of the sound, split as late as possible.** The capture thread
reads the device once. What must be left out (the app's own voice, a microphone
waiting for its key) is turned into silence first, as today. Only then is the
sound copied: 16 kHz mono for the recognizer, unchanged, and 48 kHz for the
file. So no quality can bring back what was left out, and the recognizer's path
is the same code with the same input.

**Speech takes today's path.** With Speech chosen, or with audio saving off, no
second copy is made.

**The recognizer's clock leads.** The file's copy is counted in its own samples,
three for each of the recognizer's. Every stretch of silence ends both copies at
the same place, so they cannot drift apart over a long session or after a
device change.

### Features

**F1. Three qualities** (`output/audio_file.py`)

- Speech: 16 kHz, mono, 32 kbps. Films: 48 kHz, stereo, 128 kbps. Music: 48 kHz,
  stereo, 192 kbps. An unknown name in the settings counts as Speech.
- The mixer, the limiter and the encoder take the rate and the channels from the
  quality. The limiter turns left and right down together, so a loud moment
  never moves the sound to one side.

**F2. The full copy** (`audio/convert.py`, `pipeline/stream_worker.py`)

- PC audio: a mono device goes to both sides; stereo stays as it is; 5.1 and 7.1
  are folded into stereo in the usual way, with the center and the surrounds a
  little lower. Any other number of channels: the first two.
- The microphone: the chosen input, as today, on both sides, so in the middle.
- The resampler can also make 48 kHz. A device that already runs at 48 kHz needs
  no conversion.

**F3. The setting** (`config/defaults.toml`, `app/gui.py`, `ui/settings_saving.py`)

- `[audio_file] quality = "speech"`; the others are `films` and `music`. An
  existing install starts at Speech, with nothing to migrate.
- **Audio quality** under the audio switch, usable while the switch is on:
  "Speech (32 kbps, mono): about 15 MB an hour", "Films (128 kbps, stereo): about
  58 MB an hour", "Music (192 kbps, stereo): about 86 MB an hour". A help line
  says what that means: Speech is clear for voices; Films and Music keep the full
  sound, with a left and a right side. It has a purpose for tooltips and screen
  readers.
- Changed while a file is being written, it says that it applies from the next
  session: a line with a bold "Note:" in the body style, right under the choice
  and above the help, so it is not lost among the help (Josh, 2027-01-02). The
  same message about other settings, on the Saving, Sources and Translation
  pages, has the same style.
- In Chinese, Speech is 对话 / 對話, "dialogue" (Josh, 2027-01-02).
- Restore defaults and Reset all settings know it. Presets do not hold it, as
  they hold nothing about saving.

**F4. Words and documents:** both Chinese catalogs, Settings Contract row 13,
`README.md`, both friends' guides, the data flow diagram, `llms.txt` and
`MEMORY.md`.

### Measured before the plan

On Josh's PC, 2027-01-01, one run each on 20 seconds of made-up sound, as a part
of one processor core (the PC has eight):

| Work | Cost |
|---|---|
| Encoding Speech, as today | 0.4% |
| Encoding Films / Music | 3.2% / 2.3% |
| Converting one channel from 44.1 or 96 kHz / from 192 kHz | 1.3-1.5% / 3.1% |
| The limiter at 48 kHz, quiet / loud all the time | 0.6% / 2.4% |

So well under 2% of the whole PC is expected; the load target is 50%. Sizes:
57.7 and 86.6 MB an hour. A 12 kHz tone on the left came back on the left only.
The encoder's start delay is the same 1,105 samples as today, to within 4.

### Measured after the build

On Josh's PC, 2027-01-02, one run of four minutes each: the public test slice
through the whole pipeline, both sources, from stand-in devices at 48 kHz,
translation off.

| | Speech | Music | Target |
|---|---|---|---|
| Processor, of the whole PC | 17.5% | 18.5% | at most 50% |
| Memory | 449 MB | 452 MB | at most 1,536 MB |
| Words within 1.2 s | 100% | 100% | 90% |
| Lines within their limit | 97% | 98% | 90% |
| Size of an hour | 14.4 MB | 86.5 MB | |
| Sound out of place, at 20 s and at 220 s | 0.0 ms | 0.0 ms | 50 ms |

Not run: the 60-minute endurance target, real devices at other rates, and
surround sound from a real device.

### Boundaries, targets and rules

- **Boundaries touched: none.** B1: the file is written only while saving is on,
  and never leaves the PC. B3: the device is opened as today.
- **Targets changed: none. PC-test impact: none:** the recognizer gets the same
  sound.
- **Rules:** CA2-CA5, AF1-AF5, SE2, UX10. AF2's "from the 16 kHz copies, 32 kbps"
  is the detail this feature changes, for Films and Music only. That the mix
  never clips stays.
- No new package: the encoder in use already does all three.

### Checks, each seen to fail before its code

- **Subtitles:** the recognizer gets the same samples, bit for bit, in all three
  qualities.
- **No leak:** with the app's own voice, and with the key up, a loud known sound
  reaches no file in Films or Music.
- **Full sound:** a 12 kHz tone is in Films and Music and not in Speech; left
  stays left; the microphone is equal on both sides; 5.1 and 7.1 fold as said.
- **Time:** a tone at a known moment is found within 50 ms of it, also after an
  hour's count, silence, a changed device and a reading aloud.
- **As today:** the clipping, crash, late sound, full disk and lost folder tests
  run for all three.
- **Size:** each file is within 2% of its promise.
- **The setting,** its note, three languages, and the usual gates.
- **Load:** a live run with both sources and Music, against the targets.

### Checked by hand

Josh records the same minute of a film or song in Speech, Films and Music, and
compares them: the difference is heard, with no clicks or gaps, and the voice on
his microphone is in the middle. Nothing is merged before that.

Josh, 2027-01-02, in a test version: Films sounds better than Speech and is in
stereo; Films and Music sound different; left and right are correct in both; the
voice is on both sides, from input 1 of the audio interface; no clicks or gaps; the
subtitles worked as usual. Two things to change, both done: the Chinese word for
Speech, and the note about the next session, which was hard to notice. Josh saw
both changes in a second test version the same day and approved them.
