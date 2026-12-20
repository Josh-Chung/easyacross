# Proposal for the instruction files (2026-12-20)

**For:** the manager of the instruction files (`CLAUDE.md`, `AGENTS.md`,
`GEMINI.md` and `.workflow-references/`), which agents may not change.
**From:** the builder agent, after Josh decided on the speech models for more
languages (GitHub issue #2, [URD](more-languages.md) and
[PRD](more-languages-prd.md)) on 2026-12-20.
**Status:** waiting for an answer. Issue #2 is not merged or released until
the rule has changed (the entry files' "Who Decides What").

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
