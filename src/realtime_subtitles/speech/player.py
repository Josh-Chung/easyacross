"""Windows' simple player, waveOut (docs/read-aloud.md, F2): sound from memory to the default output.

Not PortAudio: a session restarts that whenever a device changes, and two
threads that started it at the same moment crashed (2026-12-29). waveOut
shares the output like any other program, and nothing here sets a volume
(B3). Closing it stops the sound within about 12 ms.
"""

import ctypes
from ctypes import wintypes

from realtime_subtitles.speech.voices import Sound

WAVE_MAPPER = 0xFFFFFFFF  # whichever output Windows uses by default
PCM = 1
DONE = 0x1  # WHDR_DONE: this piece has been played


class _Format(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", wintypes.WORD), ("channels", wintypes.WORD), ("rate", wintypes.DWORD),
                ("bytes_per_second", wintypes.DWORD), ("block", wintypes.WORD), ("bits", wintypes.WORD),
                ("extra", wintypes.WORD)]


class _Header(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", wintypes.DWORD), ("recorded", wintypes.DWORD),
                ("user", ctypes.c_void_p), ("flags", wintypes.DWORD), ("loops", wintypes.DWORD),
                ("next", ctypes.c_void_p), ("reserved", ctypes.c_void_p)]


_winmm = ctypes.WinDLL("winmm")
_winmm.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.UINT, ctypes.POINTER(_Format),
                               ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
for _name in ("waveOutPrepareHeader", "waveOutWrite", "waveOutUnprepareHeader"):
    getattr(_winmm, _name).argtypes = [ctypes.c_void_p, ctypes.POINTER(_Header), wintypes.UINT]
for _name in ("waveOutReset", "waveOutClose"):
    getattr(_winmm, _name).argtypes = [ctypes.c_void_p]


def _check(code: int) -> None:
    if code:
        raise OSError(f"waveOut error {code}")


class WaveOut:
    """One open output for sound like the one given; for one thread."""

    def __init__(self, like: Sound):
        block = like.channels * like.bits // 8
        wanted = _Format(PCM, like.channels, like.rate, like.rate * block, block, like.bits, 0)
        self._pieces: list[tuple[_Header, bytes]] = []  # Windows reads the bytes until a piece is played
        self._handle = ctypes.c_void_p()
        _check(_winmm.waveOutOpen(ctypes.byref(self._handle), WAVE_MAPPER, ctypes.byref(wanted), None, None, 0))

    def play(self, samples: bytes) -> None:
        """After what still waits; returns at once."""
        self._forget_played()
        header = _Header(ctypes.cast(ctypes.c_char_p(samples), ctypes.c_void_p), len(samples))
        _check(_winmm.waveOutPrepareHeader(self._handle, ctypes.byref(header), ctypes.sizeof(header)))
        self._pieces.append((header, samples))
        _check(_winmm.waveOutWrite(self._handle, ctypes.byref(header), ctypes.sizeof(header)))

    def waiting(self) -> int:
        """How many pieces are playing or still to play."""
        return sum(not header.flags & DONE for header, _ in self._pieces)

    def _forget_played(self) -> None:
        for piece in [piece for piece in self._pieces if piece[0].flags & DONE]:
            _winmm.waveOutUnprepareHeader(self._handle, ctypes.byref(piece[0]), ctypes.sizeof(piece[0]))
            self._pieces.remove(piece)

    def close(self) -> None:
        """Stop at once and let go of the output."""
        if not self._handle:
            return
        _winmm.waveOutReset(self._handle)  # marks every piece as played
        for header, _ in self._pieces:
            _winmm.waveOutUnprepareHeader(self._handle, ctypes.byref(header), ctypes.sizeof(header))
        _winmm.waveOutClose(self._handle)
        self._handle = ctypes.c_void_p()
        self._pieces.clear()
