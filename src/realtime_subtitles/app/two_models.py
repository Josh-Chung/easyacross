"""Two languages at once: each on its best model, or both on one (Settings Contract row 26, docs/more-languages-prd.md F16).

Most mixes fit the memory target with each source on its best model. A heavy
mix does not: a language Parakeet hears beside a model other than the one for
English and Chinese (up to 1.9 GB, docs/pc-test-report.md). There the user
chooses: "accurate" keeps the two models together; "lighter" gives both
sources the model of many languages, which makes more mistakes. "automatic"
goes by the PC's memory. Only sources that are on count, and a microphone
ready for hold to talk (docs/hold-to-talk.md).

The lighter way saves memory, not work: it uses more of the processor
(docs/more-languages-prd.md F12, measured 2026-12-26). So it is suggested
only where memory is what runs short (Josh, 2026-12-26).
"""

import ctypes
from ctypes import wintypes
from typing import NamedTuple

from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import MICROPHONE
from realtime_subtitles.translation.choices import spoken_now

AUTOMATIC, ACCURATE, LIGHTER = "automatic", "accurate", "lighter"
SMALL_PC = 8 * 2**30  # bytes of memory: up to this, automatic is the lighter way (Josh, 2026-12-25)
MEMORY_SHORT = 90  # percent of the PC's memory in use: from here on it is what slows the app


class Heard(NamedTuple):
    """How a source is heard: what it speaks, and whether by the lighter way."""

    spoken: str
    lighter: bool


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in ("ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                                                "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]


def _memory() -> _MemoryStatus:
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError(ctypes.get_last_error())
    return status


def installed_memory() -> int:
    """The PC's memory in bytes, as Windows can use it: a little under what is built in."""
    return _memory().ullTotalPhys


def short_of_memory() -> bool:
    """Whether the PC's memory, all programs together, is nearly full now."""
    return _memory().dwMemoryLoad >= MEMORY_SHORT


def wants_lighter(settings: dict) -> bool:
    """Whether a heavy mix is to be heard the lighter way."""
    choice = settings["speech_models"]["two_at_once"]
    return choice == LIGHTER or (choice != ACCURATE and installed_memory() <= SMALL_PC)


def opened(settings: dict) -> list[str]:
    """The sources a session listens to: those that are on, and a microphone that is off but ready for hold to talk."""
    return [source for source, on in settings["sources"].items()
            if on or source == MICROPHONE and settings["hold_to_talk"]["enabled"]]


def _spoken(settings: dict) -> dict[str, str]:
    return {source: spoken_now(settings, source) for source in opened(settings)}


def heavy(settings: dict) -> bool:
    """Whether the sources that are on make a heavy mix."""
    return models.heavy_mix(_spoken(settings).values())


def hearing(settings: dict) -> dict[str, Heard]:
    """How each source that is on is heard."""
    lighter = heavy(settings) and wants_lighter(settings)
    return {source: Heard(spoken, lighter) for source, spoken in _spoken(settings).items()}


def needs(settings: dict, source: str = "") -> list[Heard]:
    """What needs a speech model: how the source is heard, on or not, and the others in a heavy mix that is heard the
    lighter way. With no source, every one that is on."""
    heard = hearing(settings)
    if not source:
        return list(heard.values())
    own = heard.get(source) or Heard(spoken_now(settings, source), False)
    return [own] + [other for name, other in heard.items() if name != source and other.lighter]
