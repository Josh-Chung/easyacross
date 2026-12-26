# Proposal for the instruction files (2026-12-20, rewritten 2026-12-25)

**For:** the manager of the instruction files (`CLAUDE.md`, `AGENTS.md`,
`GEMINI.md` and `.workflow-references/`), which agents may not change.
**From:** the builder agent, at Josh's request.
**Status:** done, 2026-12-25: the manager changed the files, with additions of
their own (RE8 and Step 3 name the lines a re-reading engine closes; RE4 counts
the load targets for every way of decoding). Kept as the record.

**What is asked, in short:**

1. The instruction files keep the rules; the numbers of the performance
   targets and of the model choice move to `docs/requirements.md`, where only
   Josh changes them.
2. Three rules about speech models grow to cover more than one model and more
   than two languages.

This replaces the earlier text of this proposal, which asked to change single
numbers.

## Part 1: the numbers move to the project

**Why:** since 2026-12-19 the project's documents decide the product details,
but every target still has its number here. So each new model or language needs
a new version of these files, though the decision is Josh's. The rules -- what
is measured, how, and who may change a target -- are the lasting part.

**What must not get weaker:** an agent may never change a target to pass its
own test. The new wording says so.

### 1a. Entry files, "Who Decides What"

All three copies.

**Now:** "These files decide the boundaries (B1-B6), the absolute rules (Rule
Enforcement), the process, the test gates with their limits, and the
performance targets (PHASE 2 Step 3)."

**Proposed:** "These files decide the boundaries (B1-B6), the absolute rules
(Rule Enforcement), the process, the test gates, and what is measured and how
(PHASE 2 Step 3, RE4). The numbers -- each performance target, and the limits
of the model choice -- are in `docs/requirements.md`, "Performance targets",
and only the user changes them."

**Now:** "If a change would widen, waive or reinterpret a boundary, an
absolute rule, a gate or a performance target, or you cannot tell -> this wins
over the rule above: stop and show the user the exact rule text. ..."

**Proposed:** take "or a performance target" out of that sentence, and add
after it:

"- **If a number in "Performance targets" is missed, or a change needs another
  one** -> report the miss with its measurement, show the user the old number
  and the new one, and wait for a clear yes. Never change it to make a check
  pass, and never report the check as passed before the yes. Record the change
  in Decision Memory with its date and reason. It needs no proposal for these
  files."

### 1b. Entry files, "Rule Enforcement"

**Now:** "Project documents decide details only, never a boundary, an absolute
rule, a gate or a performance target"

**Proposed:** "Project documents decide details and the numbers of the
performance targets, never a boundary, an absolute rule or a gate; only the
user changes a target's number"

Its "Enforced by" cell stays, with "and the targets changed" after "the
boundaries touched".

### 1c. `phase-2-execution.md`, Step 3

**Proposed:** the table keeps its rows and loses its numbers:

| Measure | Rule |
|---|---|
| Partial text on screen | the target share of words shows within its limit of the word being spoken; a language or a model may have a limit of its own |
| Final line | the target share of lines shows within each line's own limit of its last word: one limit for a line cut as the text streams in (RE8) or closed at the engine's length limit; for a line closed by the line-closing silence, that silence plus an allowance |
| Translation line | the target share of lines shows within its limit of the final line appearing (free provider, normal network) |
| Endurance | both streams for the target time with no growing backlog |
| Load | average CPU and peak memory within their limits on the design-target PC, counting every model the app keeps loaded |
| Accuracy | mixed error rate reported per candidate; no fixed pass mark |

with this line above it: "The numbers are in `docs/requirements.md`,
"Performance targets". A row with no number there is asked of the user, never
guessed."

The text under the table, on how a delay is measured, stays as it is, except
"in one 90% share", which becomes "in one share".

### 1d. `audio-and-recognition.md`, RE2 and RE4, and the glossary

- **RE2, now:** "feed chunks of 480-960 ms, not 160 ms". **Proposed:** "feed
  chunks within the range in "Performance targets", never very small ones".
- **RE4, Speed, now:** "real-time factor at most 0.5 per stream".
  **Proposed:** "real-time factor within the speed bar per stream".
- **RE4, Decision rule:** see 2a, which has no numbers.
- **`glossary.md`, "real-time factor", now:** "at most 0.5 per stream passes
  the speed bar". **Proposed:** "the speed bar is its limit per stream".

### 1e. `phase-1-discovery.md`

**Proposed:** one more item in the Settings Contract step: "Performance
targets: propose a number for each row of Step 3 and for RE2 and RE4, and have
the user confirm them. They go into `docs/requirements.md`, "Performance
targets"." Without it, a first build would have no numbers.

### What the project adds once these rules change

This section in `docs/requirements.md`. Every number is today's, except the
two marked *new*, which Josh agreed on 2026-12-25.

| Target | Number |
|---|---|
| Partial text | 90% of words within 1.2 s |
| Partial text, Japanese and Korean (SenseVoice-Small) | *new:* 90% of words within 1.5 s |
| Partial text, French and the other languages Parakeet hears | *new:* 90% of words within 2.0 s |
| Final line | 90% of lines within their limit: 2.5 s, or the line-closing silence + 1.2 s |
| Translation line | 90% of lines within 1.5 s |
| Endurance | 60 minutes |
| Load, on an Intel i7-8550U laptop | average CPU at most 50%, memory at most 1.5 GB |
| Speed bar | real-time factor at most 0.5 per stream |
| Streaming chunk | 480-960 ms |
| Default model's tie | within 1 point |
| Lead another way of decoding needs over streaming | 3 points |

## Part 2: rules for more than one model

### 2a. RE4, "Decision rule"

**Now:** "among candidates that pass the speed bar, the lowest mixed error
rate wins. The default wins a tie within 1 point, or any unclear result.
Two-pass (streaming partials, each final re-decoded offline) or
phrase-by-phrase decoding replaces streaming only if it beats it by 3 points
or more and still passes the speed bar."

**Proposed:** "among candidates that pass the speed bar and keep the whole app
within the load targets, counting every model it keeps loaded at the same
time, the lowest mixed error rate wins. If the default is one of these
candidates, it wins a tie, or any unclear result. Two-pass (streaming
partials, each final re-decoded offline), re-reading (an offline model reads
the phrase still being spoken again and again, showing each reading as partial
text) or phrase-by-phrase decoding replaces streaming only if it beats it by
the lead in "Performance targets" and still passes the speed bar. For a
language beyond English and Chinese, the lead is measured on a public test set
of that language or on recordings of the user's own audio."

The rest of RE4 stays.

**Why the memory part:** RE4 was written for one speech model. With a second
one loaded, the default English and Chinese model leaves about 40 MB of the
memory limit for the window and the translator. The smaller version of the
same model makes as many errors (9.6% against 10.0%, a tie) and needs about
390 MB less. Josh chose it on 2026-12-20; a blind second opinion agreed.

**Why re-reading:** it is neither two-pass nor phrase-by-phrase. It shows
partial text, so it keeps what RE4 says phrase-by-phrase loses: the partial
target can be measured, the echo guard has an open sentence to match (CA6),
and partials can be dropped when a stream falls behind (RE7).

**Why "or on the user's own audio":** Korean gains 2.7 points on the public
set, just under 3, but far more on Josh's Korean song.

### 2b. RE2, last sentence

**Now:** "Two-pass or phrase-by-phrase decoding replaces streaming only
through the RE4 decision rule."

**Proposed:** "Two-pass, re-reading or phrase-by-phrase decoding replaces
streaming only through the RE4 decision rule."

### 2c. RE3, "Shortlist and licenses"

**Now:** three candidates, all for English and Chinese.

**Proposed:** a second list, for other languages: SenseVoice-Small (Japanese,
Korean), Parakeet TDT 0.6B v3 (CC BY 4.0, European languages) and Nemotron 3.5
ASR (OpenMDW-1.1, the languages neither covers, and detecting the language).

**Why:** RE3 lets a candidate in only through its list. The licenses are in
[third-party-licenses.md](third-party-licenses.md).

## The measurements

10 minutes, both streams, window and translation on, 2026-12-25; English and
Chinese on the microphone:

| PC audio | 90% of words within | Finished lines in their limit | Real-time factor | Average CPU | Peak memory |
|---|---|---|---|---|---|
| French | 1.87 s | 96% | 0.33 | 20% | 1,537 MB |
| Japanese | 1.23 s | 92% | 0.32 | 19% | 949 MB |
| Korean | 1.22 s | 94% | 0.26 | 17% | 947 MB |

| | Streaming (Nemotron) | Re-reading |
|---|---|---|
| Errors on FLEURS, Japanese / Korean / French | 16.3% / 10.0% / 13.3% | 11.1% / 7.3% / 9.0% |
| Lyrics heard right, Josh's Korean song | 25% | 73% |

- French's memory holds about 73 MB of the test's own sound; the app alone
  takes about 1,464 MB, by calculation, of the 1,536 allowed.
- **Still open, for Josh:** a language Parakeet hears on one source with
  Japanese or Korean on the other misses the memory limit (1,563 MB, French
  and Japanese, 10 minutes) and the delay targets (73% and 84% of lines in
  time). This proposal does not ask to change either for it.

More in [pc-test-report.md](pc-test-report.md), "More languages", "Re-reading
trial" and "Step 5".
