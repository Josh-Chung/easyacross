"""Everything the PC plays but this app's own sound (docs/read-aloud.md, F5).

Windows' process loopback, told to leave out this process and its children
(Microsoft's AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS page, updated 2024-02-22,
read 2026-12-29; the structures and constants from the Windows SDK
10.0.26100 header audioclientactivationparams.h). Opened only while a lookup
is read aloud. It is no device but a tap on the mix, in shared mode at the
rate and channels of the output PC audio is captured from (B3), and it hears
every output, not only the default one. Unlike ordinary loopback it gives
unbroken silence while nothing plays.

All its Windows calls stay on one thread of its own, because starting takes
up to about 0.15 s and needs a COM apartment; the capture thread only takes
what has come.
"""

import ctypes
import os
import sys
import threading
import time
from ctypes import POINTER, byref, wintypes

import comtypes
import numpy as np
from comtypes import COMMETHOD, GUID, HRESULT, COMObject, IUnknown

from realtime_subtitles.audio.core_audio import com_apartment
from realtime_subtitles.audio.devices import AudioDevice

FIRST_BUILD = 20348  # Microsoft documents it from this Windows build on
VIRTUAL_DEVICE = "VAD\\Process_Loopback"
PROCESS_LOOPBACK, LEAVE_OUT = 1, 1  # AUDIOCLIENT_ACTIVATION_TYPE_, PROCESS_LOOPBACK_MODE_EXCLUDE_TARGET_PROCESS_TREE
SHARED = 0  # AUDCLNT_SHAREMODE_SHARED
LOOPBACK, CONVERT = 0x00020000, 0x80000000  # AUDCLNT_STREAMFLAGS_LOOPBACK, _AUTOCONVERTPCM
SILENT = 0x2  # AUDCLNT_BUFFERFLAGS_SILENT
FLOAT = 3  # WAVE_FORMAT_IEEE_FLOAT
VT_BLOB = 65
HOLD = 10_000_000  # 1 s in Windows' 100 ns units: a busy PC may come back late
START_SECONDS = 2.0  # Windows' longest answer waited for
POLL_SECONDS = 0.005
WARM_SECONDS = 0.05  # it begins with about 30 ms of silence, whatever plays (measured 2026-12-29)


class _Format(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", wintypes.WORD), ("channels", wintypes.WORD), ("rate", wintypes.DWORD),
                ("bytes_per_second", wintypes.DWORD), ("block", wintypes.WORD), ("bits", wintypes.WORD),
                ("extra", wintypes.WORD)]


class _Params(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("process", wintypes.DWORD), ("mode", ctypes.c_int)]


class _Blob(ctypes.Structure):  # a PROPVARIANT that holds a blob
    _fields_ = [("kind", wintypes.WORD), ("reserved", wintypes.WORD * 3), ("size", wintypes.ULONG),
                ("data", ctypes.c_void_p)]


class _IAgileObject(IUnknown):
    _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}")
    _methods_ = []


class _IOperation(IUnknown):  # IActivateAudioInterfaceAsyncOperation
    _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
    _methods_ = [COMMETHOD([], HRESULT, "GetActivateResult", (["in"], POINTER(ctypes.c_long), "result"),
                           (["in"], POINTER(POINTER(IUnknown)), "activated"))]


class _IDone(IUnknown):  # IActivateAudioInterfaceCompletionHandler
    _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
    _methods_ = [COMMETHOD([], HRESULT, "ActivateCompleted", (["in"], POINTER(_IOperation), "operation"))]


def _unused(*names: str) -> list:
    """Methods this module never calls, in their places."""
    return [COMMETHOD([], HRESULT, name, (["in"], ctypes.c_void_p, "a")) for name in names]


class _IAudioClient(IUnknown):
    _iid_ = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Initialize", (["in"], ctypes.c_int, "mode"), (["in"], wintypes.DWORD, "flags"),
                  (["in"], ctypes.c_int64, "hold"), (["in"], ctypes.c_int64, "period"),
                  (["in"], POINTER(_Format), "format"), (["in"], ctypes.c_void_p, "session")),
        *_unused("GetBufferSize", "GetStreamLatency", "GetCurrentPadding", "IsFormatSupported", "GetMixFormat",
                 "GetDevicePeriod"),
        COMMETHOD([], HRESULT, "Start"), COMMETHOD([], HRESULT, "Stop"), COMMETHOD([], HRESULT, "Reset"),
        *_unused("SetEventHandle"),
        COMMETHOD([], HRESULT, "GetService", (["in"], POINTER(GUID), "iid"),
                  (["in"], POINTER(ctypes.c_void_p), "service")),
    ]


class _ICapture(IUnknown):  # IAudioCaptureClient
    _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetBuffer", (["in"], POINTER(ctypes.c_void_p), "data"),
                  (["in"], POINTER(ctypes.c_uint32), "frames"), (["in"], POINTER(wintypes.DWORD), "flags"),
                  (["in"], ctypes.c_void_p, "position"), (["in"], ctypes.c_void_p, "time")),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], ctypes.c_uint32, "frames")),
        COMMETHOD([], HRESULT, "GetNextPacketSize", (["in"], POINTER(ctypes.c_uint32), "frames")),
    ]


class _Done(COMObject):
    _com_interfaces_ = [_IDone, _IAgileObject]  # agile: Windows calls it from a thread of its own

    def __init__(self):
        super().__init__()
        self.event = threading.Event()

    def ActivateCompleted(self, this, operation=None):
        self.event.set()
        return 0


def available() -> bool:
    return sys.platform == "win32" and sys.getwindowsversion().build >= FIRST_BUILD


def _activate():
    """An audio client on everything but this process's sound."""
    params = _Params(PROCESS_LOOPBACK, os.getpid(), LEAVE_OUT)
    blob = _Blob(kind=VT_BLOB, size=ctypes.sizeof(params), data=ctypes.cast(byref(params), ctypes.c_void_p))
    done, operation = _Done(), POINTER(_IOperation)()
    activate = ctypes.WinDLL("Mmdevapi").ActivateAudioInterfaceAsync
    activate.restype = HRESULT
    activate.argtypes = [wintypes.LPCWSTR, POINTER(GUID), POINTER(_Blob), POINTER(_IDone), POINTER(POINTER(_IOperation))]
    activate(VIRTUAL_DEVICE, byref(_IAudioClient._iid_), byref(blob), done.QueryInterface(_IDone), byref(operation))
    if not done.event.wait(START_SECONDS):
        raise OSError("Windows did not answer")
    result, activated = ctypes.c_long(), POINTER(IUnknown)()
    operation.GetActivateResult(byref(result), byref(activated))
    if result.value:
        raise OSError(f"process loopback refused: {result.value & 0xFFFFFFFF:#x}")
    return activated.QueryInterface(_IAudioClient)


class OwnSoundLeftOut:
    """Starts at once, on its own thread; ready once it gives sound, failed ("": it has not) if it cannot."""

    def __init__(self, device: AudioDevice):
        """device: the output PC audio is captured from, for its rate and channels."""
        self.device, self.ready, self.failed = device, False, ""
        self._come: list[np.ndarray] = []
        self._lock, self._closing = threading.Lock(), threading.Event()
        self._thread = threading.Thread(target=self._run, name="own-sound-left-out", daemon=True)
        self._thread.start()

    def read_ready(self) -> np.ndarray:
        """The interleaved float32 frames come since the last read."""
        with self._lock:
            come, self._come = self._come, []
        return np.concatenate(come) if come else np.zeros(0, np.float32)

    def close(self) -> None:
        """Returns at once; its thread lets go of everything."""
        self._closing.set()

    def _run(self) -> None:
        try:
            with com_apartment():
                self._capture()
        except (OSError, comtypes.COMError) as error:
            self.ready, self.failed = False, type(error).__name__

    def _capture(self) -> None:
        channels = self.device.channels
        block = 4 * channels
        wanted = _Format(FLOAT, channels, self.device.sample_rate, self.device.sample_rate * block, block, 32, 0)
        client, service = _activate(), ctypes.c_void_p()
        client.Initialize(SHARED, LOOPBACK | CONVERT, HOLD, 0, byref(wanted), None)
        client.GetService(byref(_ICapture._iid_), byref(service))
        capture = ctypes.cast(service, POINTER(_ICapture))  # takes over the reference GetService made
        client.Start()
        try:
            warming = round(WARM_SECONDS * self.device.sample_rate)  # frames
            while not self._closing.is_set():
                warming -= self._take(capture, channels)
                self.ready = warming <= 0
                time.sleep(POLL_SECONDS)
        finally:
            client.Stop()

    def _take(self, capture, channels: int) -> int:
        """Everything that waits; returns how many frames."""
        waiting, taken = ctypes.c_uint32(), 0
        capture.GetNextPacketSize(byref(waiting))
        while waiting.value:
            data, frames, flags = ctypes.c_void_p(), ctypes.c_uint32(), wintypes.DWORD()
            capture.GetBuffer(byref(data), byref(frames), byref(flags), None, None)
            count = frames.value * channels
            samples = np.zeros(count, np.float32) if flags.value & SILENT \
                else np.frombuffer(ctypes.string_at(data, 4 * count), np.float32)
            capture.ReleaseBuffer(frames.value)
            with self._lock:
                self._come.append(samples)
            taken += frames.value
            capture.GetNextPacketSize(byref(waiting))
        return taken
