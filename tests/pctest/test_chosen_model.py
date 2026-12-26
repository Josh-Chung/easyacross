"""The M2 gate's regression check: fixed WAV clips stay within the chosen
model's recorded error rate (phase-2-execution.md M2; RE4)."""

from realtime_subtitles.pctest.scoring import Score, score

# docs/pc-test-report.md, 2026-12-21: the slice decoded alone, as here, by the small X-ASR. The big one scored 108.
RECORDED = Score(103, 1057)


def test_the_chosen_model_stays_within_its_recorded_error_rate_on_the_public_slice(chosen_model_on_slice):
    reference_lines, finals = chosen_model_on_slice
    result = score("\n".join(reference_lines), " ".join(finals))
    assert result.reference_tokens == RECORDED.reference_tokens
    assert result.errors <= RECORDED.errors, f"{result.rate:.1%} against the recorded {RECORDED.rate:.1%}"
