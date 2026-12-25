"""The subtitle typeface: the bundled Noto Sans SC, then a fallback list (V1, TR3).

The font files ship inside the app: packaging/fetch_fonts.py puts them in
ui/fonts/ and checks each against ui/fonts.toml, and the build carries the
folder. load_bundled_fonts() registers them with Qt once per run. A
subtitle font names the user's family first, then the bundled face, then
Windows' own CJK face, so a line mixing Chinese and English renders in full
even when the user picks a font without Chinese -- and still renders, in
Windows' face, if the bundled files are missing.

After those come Windows' faces for every other script (issue #2, PRD F11):
left to itself, Qt picked Adobe's for Korean and Hindi, which few PCs have.
The bundled face lacks some Latin letters (Turkish, Czech, Polish) and
Cyrillic and Greek ones; filled in one by one they would mix two faces inside
a word, so font_for() gives such a text one face for all its letters.
"""

import re
import tomllib
import unicodedata
from functools import cache
from importlib import resources

from PySide6.QtGui import QFont, QFontDatabase, QRawFont, QTextLayout

from realtime_subtitles.ui import tokens

_FONT_SUFFIX = ".otf"
_CYRILLIC_OR_GREEK = re.compile("[\u0370-\u052f\u1c80-\u1c8f\u1f00-\u1fff\u2de0-\u2dff\ua640-\ua69f]")
_MORE_LATIN = re.compile("[\u0100-\u024f\u1e00-\u1eff]")
_loaded: list[str] | None = None


def load_bundled_fonts() -> list[str]:
    """Register the bundled font files with Qt (once); the families they hold."""
    global _loaded
    if _loaded is None:
        package = resources.files(__package__)
        pins = tomllib.loads(package.joinpath("fonts.toml").read_text(encoding="utf-8"))
        families: set[str] = set()
        for name in (pin["name"] for pin in pins["files"] if pin["name"].endswith(_FONT_SUFFIX)):
            path = package.joinpath("fonts", name)
            if path.is_file() and (font_id := QFontDatabase.addApplicationFont(str(path))) >= 0:
                families.update(QFontDatabase.applicationFontFamilies(font_id))
        _loaded = sorted(families)
    return list(_loaded)


def subtitle_font(look, size: int, bold: bool = False) -> QFont:
    """The user's family, then the bundled face, then Windows' CJK face, at size points."""
    font = QFont()
    font.setFamilies(list(dict.fromkeys([look.font_family, tokens.FONT_FAMILY, tokens.FONT_FALLBACK,
                                        *tokens.FONT_SCRIPTS])))
    font.setPointSize(size)
    font.setWeight(QFont.Weight(tokens.WEIGHTS["weight_bold" if bold else "weight_regular"]))
    return font


@cache
def _bundled_has(letter: str) -> bool:
    font = QFont()
    font.setFamilies([tokens.FONT_FAMILY])
    return QRawFont.fromFont(font).supportsCharacter(ord(letter))


def font_for(text: str, font: QFont) -> QFont:
    """font, or, where the bundled face lacks a letter of text, the same with Windows' face for letters first. A
    font of the user's own choice stays first."""
    families = font.families()
    if families[0] not in (tokens.FONT_FAMILY, tokens.FONT_TRADITIONAL):
        return font
    if not _CYRILLIC_OR_GREEK.search(text) and all(map(_bundled_has, set(_MORE_LATIN.findall(text)))):
        return font
    one_face = QFont(font)
    one_face.setFamilies([tokens.FONT_LETTERS, *(family for family in families if family != tokens.FONT_LETTERS)])
    return one_face


def right_to_left(text: str) -> bool:
    """Whether most letters of text are written right to left: a name in Latin letters does not turn an Arabic line."""
    kinds = [unicodedata.bidirectional(character) for character in text]
    return sum(kind in ("R", "AL") for kind in kinds) > kinds.count("L")


def _glyph_runs(text: str, font: QFont) -> list:
    layout = QTextLayout(text, font)
    layout.beginLayout()
    while (line := layout.createLine()).isValid():
        line.setLineWidth(float(len(text) * font.pointSize() * 4))  # wide enough for one line
    layout.endLayout()
    return layout.glyphRuns()


def missing_glyphs(text: str, font: QFont) -> int:
    """How many characters of text no font in the list can draw (each would show as an empty box)."""
    return sum(1 for run in _glyph_runs(text, font) for index in run.glyphIndexes() if index == 0)


def families_used(text: str, font: QFont) -> set[str]:
    """The font families that actually draw text."""
    return {run.rawFont().familyName() for run in _glyph_runs(text, font)}
