"""A made-up signing key for the tests, by Windows' own functions; the real one is in a YubiKey."""

import ctypes
import hashlib


class MadeUpKey:
    def __init__(self):
        self._bcrypt, pointer, number = ctypes.WinDLL("bcrypt"), ctypes.c_void_p, ctypes.c_ulong
        for function, kinds in {
            "BCryptOpenAlgorithmProvider": [ctypes.POINTER(pointer), ctypes.c_wchar_p, ctypes.c_wchar_p, number],
            "BCryptGenerateKeyPair": [pointer, ctypes.POINTER(pointer), number, number],
            "BCryptFinalizeKeyPair": [pointer, number],
            "BCryptExportKey": [pointer, pointer, ctypes.c_wchar_p, ctypes.c_char_p, number, ctypes.POINTER(number), number],
            "BCryptSignHash": [pointer, pointer, ctypes.c_char_p, number, ctypes.c_char_p, number, ctypes.POINTER(number), number],
        }.items():
            getattr(self._bcrypt, function).argtypes = kinds
        algorithm, self._key = pointer(), pointer()
        assert self._bcrypt.BCryptOpenAlgorithmProvider(algorithm, "ECDSA_P256", None, 0) == 0
        assert self._bcrypt.BCryptGenerateKeyPair(algorithm, self._key, 256, 0) == 0
        assert self._bcrypt.BCryptFinalizeKeyPair(self._key, 0) == 0
        blob, size = ctypes.create_string_buffer(72), number()
        assert self._bcrypt.BCryptExportKey(self._key, None, "ECCPUBLICBLOB", blob, 72, size, 0) == 0
        self.public = blob.raw[8:].hex()

    def sign(self, data: bytes) -> bytes:
        digest, out, size = hashlib.sha256(data).digest(), ctypes.create_string_buffer(64), ctypes.c_ulong()
        assert self._bcrypt.BCryptSignHash(self._key, None, digest, 32, out, 64, size, 0) == 0
        return out.raw
