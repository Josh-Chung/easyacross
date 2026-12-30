"""Whether an installer is one the project released (docs/app-updates.md F3).

Beside each installer a release holds a small file with a signature, made by
the key in the maintainer's YubiKey (packaging/sign_release.py). What it signs
names the version, the size and the SHA-256, so a real signature serves for no
other version and no other file. Windows' own function checks it: ECDSA with
the curve P-256. Standard library only: the signing script uses it too.
"""

import base64
import ctypes
import hashlib
import struct

SUFFIX = ".sig"
# Public keys, x and y in hex. A signature by any of them counts, so that a new key can be added while the old one
# still signs. Public by nature: they check signatures and cannot make one.
KEYS: tuple[str, ...] = ()

_P256_PUBLIC = 0x31534345  # BCRYPT_ECDSA_PUBLIC_P256_MAGIC (bcrypt.h)


def signed_text(version: str, size: int, sha256: str) -> bytes:
    return f"EasyAcross update\nversion {version}\nsize {size}\nsha256 {sha256.lower()}\n".encode("ascii")


def written(signature: bytes) -> str:
    """The signature file's text."""
    return base64.b64encode(signature).decode("ascii") + "\n"


def is_ours(text: str, version: str, size: int, sha256: str, keys: tuple[str, ...] | None = None) -> bool:
    """Whether the signature file's text is a signature of this installer by one of the keys."""
    try:
        signature = base64.b64decode(text.strip(), validate=True)
        signed = signed_text(version, size, sha256)
    except ValueError:
        return False
    if len(signature) != 64:  # two numbers of 32 bytes
        return False
    return any(_signed_by(bytes.fromhex(key), signed, signature) for key in (KEYS if keys is None else keys))


def _signed_by(key: bytes, data: bytes, signature: bytes) -> bool:
    bcrypt = ctypes.WinDLL("bcrypt")
    pointer, number = ctypes.c_void_p, ctypes.c_ulong
    bcrypt.BCryptOpenAlgorithmProvider.argtypes = [ctypes.POINTER(pointer), ctypes.c_wchar_p, ctypes.c_wchar_p, number]
    bcrypt.BCryptImportKeyPair.argtypes = [pointer, pointer, ctypes.c_wchar_p, ctypes.POINTER(pointer), ctypes.c_char_p,
                                           number, number]
    bcrypt.BCryptVerifySignature.argtypes = [pointer, pointer, ctypes.c_char_p, number, ctypes.c_char_p, number, number]
    bcrypt.BCryptDestroyKey.argtypes = [pointer]
    bcrypt.BCryptCloseAlgorithmProvider.argtypes = [pointer, number]
    algorithm, public = pointer(), pointer()
    if bcrypt.BCryptOpenAlgorithmProvider(ctypes.byref(algorithm), "ECDSA_P256", None, 0):
        return False
    try:
        blob = struct.pack("<II", _P256_PUBLIC, 32) + key
        if bcrypt.BCryptImportKeyPair(algorithm, None, "ECCPUBLICBLOB", ctypes.byref(public), blob, len(blob), 0):
            return False
        digest = hashlib.sha256(data).digest()
        return bcrypt.BCryptVerifySignature(public, None, digest, len(digest), signature, len(signature), 0) == 0
    finally:
        if public:
            bcrypt.BCryptDestroyKey(public)
        bcrypt.BCryptCloseAlgorithmProvider(algorithm, 0)
