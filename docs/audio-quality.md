# Audio quality

A PHASE 1 feature iteration
(`.workflow-references/phase-1-discovery.md`), started 2027-01-01. Josh put it
on the waiting list on 2026-12-11.

## User requirements (URD)

**Status: draft, waiting for Josh's yes.**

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
| **Speech** (the default) | As today: mono, 32 kbps | About 15 MB an hour |
| **Films** | Full sound, stereo, 128 kbps | About 58 MB an hour |
| **Music** | Full sound, stereo, 192 kbps | About 86 MB an hour |

- Each choice shows its size, and no technical word such as kbps.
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
