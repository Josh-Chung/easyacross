"""Only an installer signed by the project's key is trusted (updates/signature.py, packaging/sign_release.py)."""

import hashlib
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2] / "packaging")]
import sign_release  # noqa: E402
from signing import MadeUpKey  # noqa: E402

from realtime_subtitles.updates.signature import KEYS, is_ours, signed_text, written  # noqa: E402

OURS, OTHER = MadeUpKey(), MadeUpKey()
SHA = hashlib.sha256(b"installer").hexdigest()
GOOD = written(OURS.sign(signed_text("0.6.0", 9, SHA)))


def test_a_signature_counts_for_its_own_version_size_and_file_only():
    assert is_ours(GOOD, "0.6.0", 9, SHA, (OURS.public,)) and is_ours(GOOD, "0.6.0", 9, SHA.upper(), (OURS.public,))
    assert not is_ours(GOOD, "0.7.0", 9, SHA, (OURS.public,))
    assert not is_ours(GOOD, "0.6.0", 10, SHA, (OURS.public,))
    assert not is_ours(GOOD, "0.6.0", 9, hashlib.sha256(b"another").hexdigest(), (OURS.public,))


def test_a_signature_by_any_known_key_counts_and_by_no_other():
    assert is_ours(GOOD, "0.6.0", 9, SHA, (OTHER.public, OURS.public))
    assert not is_ours(GOOD, "0.6.0", 9, SHA, (OTHER.public,)) and not is_ours(GOOD, "0.6.0", 9, SHA, ())


@pytest.mark.parametrize("text", ["", "\n", "not base64!", "é", GOOD[:40], "A" * 88, written(b"\0" * 64), written(b"1" * 65),
                                  "<html>Not found</html>"])
def test_anything_else_is_refused(text):
    assert not is_ours(text, "0.6.0", 9, SHA, (OURS.public,))


def test_every_key_in_the_app_is_a_whole_public_key():
    assert all(len(bytes.fromhex(key)) == 64 for key in KEYS)


def test_the_script_signs_what_the_app_accepts_and_leaves_nothing_otherwise(tmp_path):
    installer = tmp_path / "EasyAcross-Setup-0.6.0.exe"
    installer.write_bytes(b"installer")
    beside = tmp_path / "EasyAcross-Setup-0.6.0.exe.sig"
    with pytest.raises(ValueError):
        sign_release.sign(installer, OTHER.sign, (OURS.public,))
    assert not beside.exists()
    assert sign_release.sign(installer, OURS.sign, (OURS.public,)) == beside
    assert is_ours(beside.read_text(encoding="ascii"), "0.6.0", 9, SHA, (OURS.public,))
    with pytest.raises(ValueError):
        sign_release.sign(installer.rename(tmp_path / "setup.exe"), OURS.sign, (OURS.public,))
