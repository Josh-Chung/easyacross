"""The Sandbox check of the installer as the app runs it (packaging/self_update_gate.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packaging"))
import self_update_gate as gate  # noqa: E402


def test_every_round_must_end_whole_and_open(tmp_path):
    checks = tmp_path / "checks.txt"
    checks.write_text("\n".join(gate.EXPECTED) + "\n", encoding="utf-8-sig")
    assert gate.verdict(tmp_path)[1]
    for wrong in ("MIXED", "NOT OPEN", "FILES LEFT BEHIND"):
        checks.write_text("\n".join(gate.EXPECTED).replace("whole", wrong, 1), encoding="utf-8")
        report, passed = gate.verdict(tmp_path)
        assert not passed and "expected: installed" in report
    checks.unlink()
    assert not gate.verdict(tmp_path)[1]


def test_the_sandbox_has_no_network_and_every_round_uses_the_app_s_own_switch(tmp_path):
    assert "<Networking>Disable</Networking>" in gate.config(tmp_path, tmp_path)
    assert "/REOPEN=" in gate.steps() and "@" not in gate.steps().replace("@'", "")
