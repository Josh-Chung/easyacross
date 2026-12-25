# Proposal for the instruction files (2026-12-20)

**For:** the manager of the instruction files (`CLAUDE.md`, `AGENTS.md`,
`GEMINI.md` and `.workflow-references/`), which agents may not change.
**From:** the builder agent, after Josh decided on the speech models for more
languages (GitHub issue #2, [URD](more-languages.md) and
[PRD](more-languages-prd.md)) on 2026-12-20.
**Status:** waiting for an answer. Issue #2 is not merged or released until
the rules have changed (the entry files' "Who Decides What"). Three more
sections were added on 2026-12-25, after Josh chose re-reading.

## RE4: the memory limit comes before the default's tie win

**Where:** `.workflow-references/audio-and-recognition.md`, RE4, "Decision
rule".

**Now:** "among candidates that pass the speed bar, the lowest mixed error
rate wins. The default wins a tie within 1 point, or any unclear result."

**Proposed:** "among candidates that pass the speed bar and keep the whole
app within Step 3's load targets (average CPU and memory), counting every
model the app keeps loaded at the same time, the lowest mixed error rate
wins. If the default is one of these candidates, it wins a tie within 1
point, or any unclear result."

**Why:** RE4 was written for an app with one speech model. Issue #2 loads a
second one, for languages beyond English and Chinese. Two rules then ask for
different models:

| | Errors in 1,684 | Memory beside the second model, without the window and translator |
|---|---|---|
| Today's default, `x-asr-zh-en-480ms` | 169 (10.0%) | 1,496 MB (2 minutes) |
| The small one, `x-asr-zh-en-480ms-int8` | 162 (9.6%) | 1,104 MB (10 minutes) |

- The error rates are 0.4 points apart, a tie, so RE4 keeps the default.
- Step 3 allows the whole app "memory at most 1.5 GB" (1,536 MB). The default
  leaves 40 MB for the window and the translator. Today the app takes about
  70 MB more than its model does alone (868 MB against 801 MB), so the
  default is expected to pass the limit. This is an estimate: the app with
  both models is not built yet.

**What Josh decided:** the small model, with the memory limit coming first. A
blind second opinion picked the same and rated it clear.

**What stays:** the speed bar, the 1-point tie, the 3-point rule for
phrase-by-phrase decoding, and every performance target. An app with one
model chooses as before, as long as that model keeps it within the load
targets.

The measurements are in [pc-test-report.md](pc-test-report.md), "More
languages".

## RE2 and RE4: re-reading, a third way to decode (added 2026-12-25)

**Where:** `.workflow-references/audio-and-recognition.md`, RE2's last
sentence and RE4's "Decision rule".

**Now:** RE2: "Two-pass or phrase-by-phrase decoding replaces streaming only
through the RE4 decision rule." RE4: "Two-pass (streaming partials, each
final re-decoded offline) or phrase-by-phrase decoding replaces streaming
only if it beats it by 3 points or more and still passes the speed bar."

**Proposed:** name re-reading beside them, in both places: "Two-pass,
re-reading (an offline model reads the phrase still being spoken again at
a fixed step, showing each reading as partial text) or phrase-by-phrase
decoding ...". For a language beyond English and Chinese, the 3 points are
measured on a public test set of that language (FLEURS) and on recordings
of the user's own videos.

**Why:** re-reading is neither two-pass nor phrase-by-phrase. It shows
partial text, so it keeps what RE4 says phrase-by-phrase loses: Step 3's
partial target can be measured, the echo guard has an open sentence to
match (CA6), and partials can be dropped when a stream falls behind (RE7).
Josh chose it on 2026-12-25 for Japanese, Korean and Parakeet's European
languages; English and Chinese keep streaming X-ASR.

| | Today (streaming Nemotron) | Re-reading |
|---|---|---|
| FLEURS errors in the app, Japanese / Korean / French | 16.3% / 10.0% / 13.3% | 11.1% / 7.3% / 9.0% |
| Lyrics heard right, Korean song | 25% | 75% |
| Speech with no new text over 2 s, French film, 2 1/2 min | 18 s | 5 s |
| Shown characters that change later | 0% | 16-22% |

**Korean is under the 3 points on FLEURS** (2.7). Its case rests on Josh's
own Korean song and film, which is why the proposed rule counts both. English
alone gained only 2.4 points, so it streams with Nemotron again (Josh,
2026-12-25).

**Speed bar, both streams for 10 minutes, window and translation on:** real-time
factor 0.33 (French), 0.32 (Japanese), 0.26 (Korean); the limit is 0.5.

## Step 3: partial text of a re-read language (added 2026-12-25)

**Where:** `.workflow-references/phase-2-execution.md`, Step 3, "Partial text
on screen".

**Now:** "90% of words within 1.2 s of the word being spoken".

**Proposed:** "90% of words within 1.2 s of the word being spoken; for a
language that is re-read (RE2), within 1.5 s with SenseVoice-Small and within
2.0 s with Parakeet".

**Why:** a re-read word shows only when the growing phrase is read again, and
a longer phrase takes longer to read. Measured over 10 minutes, both streams,
window and translation on:

| | 90% of words within | Finished lines in their limit (target 90%) | Average CPU | Peak memory |
|---|---|---|---|---|
| French | 1.87 s | 96% | 20% | 1,537 MB |
| Japanese | 1.23 s | 92% | 19% | 949 MB |
| Korean | 1.22 s | 94% | 17% | 947 MB |

- **No other target is asked to change.** French's memory holds about 73 MB
  of the test's own sound; the app alone takes about 1,464 MB, by calculation,
  of the 1,536 allowed.
- **Still open:** a Parakeet language on one source with Japanese or Korean
  on the other took 1,603 MB in a one-minute run, over the limit. Josh decides
  what the app does then; the memory limit is not asked to change.

## RE3: Parakeet joins the shortlist for languages beyond the pair (added 2026-12-25)

**Where:** RE3, "Shortlist and licenses".

**Now:** the shortlist names X-ASR, the 2023 bilingual Zipformer and
SenseVoice-Small, all for English and Chinese.

**Proposed:** a second list for the other languages: SenseVoice-Small
(Japanese, Korean), Parakeet TDT 0.6B v3 (CC BY 4.0, 25 European languages)
and Nemotron 3.5 ASR (OpenMDW-1.1, the languages neither covers, and
detecting the language). Its licenses are recorded in
`docs/third-party-licenses.md`.

**Why:** RE3 was written for English and Chinese only. Issue #2 needs models
for other languages, and RE3 lets a candidate in only through its list.

The measurements are in [pc-test-report.md](pc-test-report.md), "Re-reading
trial" and "Step 5".
