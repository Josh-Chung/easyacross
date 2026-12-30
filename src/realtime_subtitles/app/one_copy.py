"""One copy of the app at a time (docs/review-reminder.md F6).

The first copy holds a named Windows event for as long as it runs. A copy
opened later finds the name taken, sets the event and ends; the first then
shows its subtitle window. Two copies would compete for the hotkeys and
write the same settings and cards. Windows frees the name when the copy that
holds it ends, however it ends.
"""

import ctypes
import threading
from ctypes import wintypes
from typing import Callable

WITH_WINDOWS = "--with-windows"  # Windows started it at sign-in (infra/windows_startup.py)
NAME = "Local\\EasyAcross-one-copy"  # Local: each signed-in user has their own
_ERROR_ALREADY_EXISTS = 183
_INFINITE = 0xFFFFFFFF

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD


class OneCopy:
    """first: whether this is the only copy. If Windows gives no event at all, the app opens as if it were."""

    def __init__(self, name: str | None = None):
        ctypes.set_last_error(0)
        self._event = _kernel32.CreateEventW(None, False, False, name or NAME)
        self.first = not (self._event and ctypes.get_last_error() == _ERROR_ALREADY_EXISTS)
        self._waiter: threading.Thread | None = None
        self._closing = False

    def tell(self) -> None:
        """Ask the first copy to show itself."""
        if self._event:
            _kernel32.SetEvent(self._event)

    def listen(self, asked: Callable[[], None]) -> None:
        """asked() is called, on a thread of its own, each time a later copy asks."""
        if not self._event or not self.first:
            return

        def wait() -> None:
            while _kernel32.WaitForSingleObject(self._event, _INFINITE) == 0 and not self._closing:
                asked()

        self._waiter = threading.Thread(target=wait, name="one-copy", daemon=True)
        self._waiter.start()

    def close(self) -> None:
        """Let go of the name, so the next copy is the first."""
        self._closing = True
        if self._waiter is not None:
            _kernel32.SetEvent(self._event)
            self._waiter.join()
            self._waiter = None
        if self._event:
            _kernel32.CloseHandle(self._event)
            self._event = None


def shown_by_the_open_copy(arguments: list[str]) -> bool:
    """Whether a copy is open already, for an app started with these arguments: that copy is asked to show itself,
    unless Windows started this one. A command, such as --decode-wav, runs beside an open copy."""
    if any(argument != WITH_WINDOWS for argument in arguments):
        return False
    copy = OneCopy()
    if not copy.first and WITH_WINDOWS not in arguments:
        copy.tell()
    copy.close()
    return not copy.first
