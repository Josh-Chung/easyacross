"""Two languages at once: each on its best model, or both on one (Settings Contract row 26, docs/more-languages-prd.md F16).

Most mixes fit the memory target with each source on its best model. A heavy
mix does not: a language Parakeet hears beside a model other than the one for
English and Chinese (up to 1.9 GB, docs/pc-test-report.md). There the user
chooses: "accurate" keeps the two models together; "lighter" gives both
sources the model of many languages, which makes more mistakes. "automatic"
goes by the PC's memory. Only sources that are on count.
"""

import ctypes
from ctypes import wintypes
from typing import NamedTuple

from realtime_subtitles.recognition import models
from realtime_subtitles.translation.choices import spoken_now

AUTOMATIC, ACCURATE, LIGHTER = "automatic", "accurate", "lighter"
SMALL_PC = 8 * 2**30  # bytes of memory: up to this, automatic is the lighter way (Josh, 2026-12-25)


class Heard(NamedTuple):
    """How a source is heard: what it speaks, and whether by the lighter way."""

    spoken: str
    lighter: bool


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in ("ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                                                "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]


def installed_memory() -> int:
    """The PC's memory in bytes, as Windows can use it: a little under what is built in."""
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError(ctypes.get_last_error())
    return status.ullTotalPhys


def wants_lighter(settings: dict) -> bool:
    """Whether a heavy mix is to be heard the lighter way."""
    choice = settings["speech_models"]["two_at_once"]
    return choice == LIGHTER or (choice != ACCURATE and installed_memory() <= SMALL_PC)


def _spoken(settings: dict) -> dict[str, str]:
    return {source: spoken_now(settings, source) for source, on in settings["sources"].items() if on}


def heavy(settings: dict) -> bool:
    """Whether the sources that are on make a heavy mix."""
    return models.heavy_mix(_spoken(settings).values())


def hearing(settings: dict) -> dict[str, Heard]:
    """How each source that is on is heard."""
    lighter = heavy(settings) and wants_lighter(settings)
    return {source: Heard(spoken, lighter) for source, spoken in _spoken(settings).items()}
