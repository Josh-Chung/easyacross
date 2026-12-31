"""How large this user asked Windows to make text: Settings > Accessibility > Text size.

UISettings.TextScaleFactor, from 1 to 2.25 (learn.microsoft.com, "UISettings.
TextScaleFactor Property", read 2026-12-31). Windows applies it by itself to
WinUI apps and, in desktop programs, only to menus, icons and toolbars. The
interface's id is the one in Windows' own metadata (Windows.UI.winmd).
"""

import ctypes
from ctypes import HRESULT, POINTER, byref, c_double, c_void_p, c_wchar_p

from comtypes import COMMETHOD, GUID, COMError, IUnknown

LARGEST = 2.25


class _UISettings2(IUnknown):
    _iid_ = GUID("{BAD82401-2721-44F9-BB91-2BB228BE442F}")
    _methods_ = [
        COMMETHOD([], HRESULT, "_unused_GetIids"),  # the first three are IInspectable's
        COMMETHOD([], HRESULT, "_unused_GetRuntimeClassName"),
        COMMETHOD([], HRESULT, "_unused_GetTrustLevel"),
        COMMETHOD([], HRESULT, "TextScaleFactor", (["out"], POINTER(c_double), "value")),
    ]


def _ask_windows() -> float:
    windows, name = ctypes.OleDLL("combase"), c_void_p()
    kind = "Windows.UI.ViewManagement.UISettings"
    windows.WindowsCreateString(c_wchar_p(kind), len(kind), byref(name))
    try:
        made = POINTER(IUnknown)()
        windows.RoActivateInstance(name, byref(made))
        return made.QueryInterface(_UISettings2).TextScaleFactor()
    finally:
        windows.WindowsDeleteString(name)


def text_scale(ask=_ask_windows) -> float:
    """1.0 when Windows does not say; needs a thread with COM started, as the one with the windows is."""
    try:
        return min(max(ask(), 1.0), LARGEST)
    except (OSError, COMError):
        return 1.0
