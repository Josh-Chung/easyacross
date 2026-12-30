"""Sign an installer with the YubiKey (docs/app-updates.md F9).

    .venv-release/Scripts/python packaging/sign_release.py [installer]

The maintainer runs it in a terminal of their own, types the YubiKey's PIN and
touches it when it blinks. Without an installer named, it takes the one
packaging/make_installer.py built. It writes the signature file beside the
installer, after checking it the way the app will. The private key never
leaves the YubiKey, and the PIN is neither shown nor kept.

Its environment is made with:

    uv venv .venv-release --python 3.12
    uv pip install --python .venv-release/Scripts/python.exe --require-hashes -r requirements-release.txt
"""

import getpass
import hashlib
import re
import sys
from pathlib import Path
from typing import Callable

import make_installer

sys.path.insert(0, str(make_installer.ROOT / "src"))
from realtime_subtitles.updates import signature  # noqa: E402

NAME = re.compile(r"EasyAcross-Setup-(\d+\.\d+\.\d+)\.exe")


def sign(installer: Path, signer: Callable[[bytes], bytes], keys: tuple[str, ...] | None = None) -> Path:
    """Write the installer's signature file; raises ValueError when the app would refuse it."""
    name = NAME.fullmatch(installer.name)
    if name is None:
        raise ValueError(f"{installer.name}: not an installer's name")
    with installer.open("rb") as file:
        sha256 = hashlib.file_digest(file, "sha256").hexdigest()
    version, size = name[1], installer.stat().st_size
    text = signature.written(signer(signature.signed_text(version, size, sha256)))
    if not signature.is_ours(text, version, size, sha256, keys):
        raise ValueError("The app does not know the key that signed this (KEYS in updates/signature.py)")
    beside = installer.with_name(installer.name + signature.SUFFIX)
    beside.write_text(text, encoding="ascii", newline="\n")
    return beside


def with_yubikey(data: bytes) -> bytes:
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    from cryptography.hazmat.primitives.hashes import SHA256
    from ykman.device import list_all_devices
    from yubikit.core.smartcard import SmartCardConnection
    from yubikit.piv import KEY_TYPE, SLOT, PivSession

    found = list_all_devices()
    if len(found) != 1:
        raise ValueError(f"{len(found)} YubiKeys are plugged in; plug in the one that signs")
    print(data.decode("ascii"))
    with found[0][0].open_connection(SmartCardConnection) as connection:
        session = PivSession(connection)
        session.verify_pin(getpass.getpass("YubiKey PIN: "))
        print("Touch the YubiKey when it blinks ...", flush=True)
        r, s = decode_dss_signature(session.sign(SLOT.SIGNATURE, KEY_TYPE.ECCP256, data, SHA256()))
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def main() -> int:
    installer = Path(sys.argv[1]) if len(sys.argv) == 2 else make_installer.installer_path(make_installer.version())
    if not installer.is_file():
        print(f"No installer at {installer}: build it first (packaging/make_installer.py)")
        return 1
    try:
        print(f"Signed: {sign(installer, with_yubikey)}")
    except Exception as error:  # a wrong PIN, no touch in time, a key pulled out: each has its own class
        print(f"Not signed: {type(error).__name__}: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
