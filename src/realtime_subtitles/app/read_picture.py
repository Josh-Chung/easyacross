"""--read-picture: reads the text in a picture file, as a screen lookup reads the box (docs/screen-lookup.md F2).

It shows that a build holds everything the reader needs: the main module has
loaded the speech engine's ONNX Runtime by then, so both run in one program.
"""

from pathlib import Path
from typing import TextIO

from PySide6.QtGui import QImage

from realtime_subtitles.app.model_download import ModelNotReady
from realtime_subtitles.app.screen_text import ScreenText
from realtime_subtitles.app.selfcheck import write_report
from realtime_subtitles.ui.screen_box import pixels_of


def read_picture_command(path: Path, out: TextIO) -> int:
    image = QImage(str(path))
    if image.isNull():
        write_report(f"Not a picture this app can open: {path}", out)
        return 1
    reader = ScreenText()
    try:
        text = reader.read(pixels_of(image))
    except ModelNotReady as problem:
        write_report(str(problem), out)
        return 1
    finally:
        reader.close()
    write_report(text or "No text was found.", out)
    return 0
