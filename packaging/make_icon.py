"""The programs' icon file, drawn by the app itself (packaging-and-release.md PK1).

Windows shows a program's own icon in Explorer, the Start menu, Task Manager
and the list of startup apps. The build makes the file from the mark the tray
shows (ui/tray.py), so there is no second picture to keep in step.

An .ico file holds one picture per size: up to 64 pixels as plain bitmaps,
which every reader of icons knows, and 256 pixels as a PNG.
"""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from realtime_subtitles.ui.tray import ICON_SIZES, app_mark

LARGE = 256  # Explorer's large views


def _bitmap(image: QImage) -> bytes:
    size = image.width()
    image = image.convertToFormat(QImage.Format.Format_ARGB32).flipped()  # rows run from the bottom up
    mask = bytes((size + 31) // 32 * 4 * size)  # the old one-bit mask, unused: the pixels carry their own alpha
    pixels = bytes(image.constBits())
    # the height counts the mask too
    return struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0) + pixels + mask


def _png(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return buffer.data().data()


def icon_bytes() -> bytes:
    pictures = [(size, _bitmap(app_mark(size))) for size in ICON_SIZES] + [(LARGE, _png(app_mark(LARGE)))]
    header, offset = struct.pack("<HHH", 0, 1, len(pictures)), 6 + 16 * len(pictures)
    for size, data in pictures:
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)  # 0 stands for 256
        offset += len(data)
    return header + b"".join(data for _, data in pictures)


def write(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(icon_bytes())
    return str(path)
