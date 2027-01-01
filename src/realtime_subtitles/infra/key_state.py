"""Whether one key is down now, whichever program has the keyboard (docs/hold-to-talk.md).

Windows is only asked, about the one key named: no press is taken from
another program, and no other key is read.
"""

import ctypes

# the keys that hold to talk can use, by their name in the settings: Windows' virtual-key codes
KEYS = {"right_ctrl": 0xA3, "right_alt": 0xA5, "right_shift": 0xA1, "f8": 0x77, "f9": 0x78}
DEFAULT_KEY = "right_ctrl"

_user32 = ctypes.WinDLL("user32")
_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short


def key_down(code: int) -> bool:
    return _user32.GetAsyncKeyState(code) < 0
