"""The programs' icon file is the app's own mark (packaging/make_icon.py)."""

import re
import sys
from pathlib import Path

from PySide6.QtGui import QImage, QImageReader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packaging"))
import make_icon  # noqa: E402

from realtime_subtitles.ui.tray import ICON_SIZES, app_mark  # noqa: E402


def test_every_size_in_the_file_is_the_mark_the_tray_shows(tmp_path):
    reader, shown = QImageReader(make_icon.write(tmp_path / "new" / "app.ico")), {}
    for number in range(reader.imageCount()):
        reader.jumpToImage(number)
        image = reader.read()
        shown[image.width()] = image.convertToFormat(QImage.Format.Format_ARGB32)
    assert sorted(shown) == [*ICON_SIZES, make_icon.LARGE]
    for size, image in shown.items():
        assert image == app_mark(size).convertToFormat(QImage.Format.Format_ARGB32), size
        assert image.pixelColor(0, 0).alpha() < 255 and image.pixelColor(size // 2, size // 4).alpha() == 255


def test_both_programs_of_the_build_carry_it():
    spec = (ROOT / "packaging" / "realtime_subtitles.spec").read_text(encoding="utf-8")
    assert len(re.findall(r"= EXE\(", spec)) == len(re.findall(r"^    icon=icon,$", spec, re.M)) == 2
