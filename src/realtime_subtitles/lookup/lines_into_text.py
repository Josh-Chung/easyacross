"""Puts the lines read from a picture back together as they were written (docs/screen-lookup.md F3).

Text that wrapped at an edge becomes sentences again; code, lists and short
messages keep their lines. What tells them apart: a line wrapped if the next
line's first word had no room left on it.
"""

import re
import unicodedata
from dataclasses import dataclass

from realtime_subtitles.lookup.screen_reader import Line

SAME_ROW = 0.5  # two pieces stand in one row if they share this part of the lower one's height
APART = 0.9  # line heights: more room than this between two rows is a new paragraph
ENDS_A_LINE = re.compile(r"[{};]$|[)\]]:$")  # a line of code ends like this, whatever its length
BEGINS_A_LINE = re.compile(r"(#|//|[-*•·] |\d{1,2}[.)] )")
COLUMNS_APART = 2.0  # line heights: pieces of one row this far from each other are cells of a table
INDENT = 1.5  # characters: a row this far in is indented


def _wide(character: str) -> bool:
    """A Chinese character or mark: no space around it, and a line may break before it."""
    return unicodedata.east_asian_width(character) in "WF"


def _units(text: str) -> float:
    """The text's width, in narrow characters."""
    return sum(2.0 if _wide(character) else 1.0 for character in text)


@dataclass(frozen=True)
class _Row(Line):
    cells: bool = False  # its pieces stand far apart, as in a table


def _rows(lines: list[Line]) -> list[_Row]:
    """The pieces in reading order, those beside each other joined into one row."""
    rows: list[list[Line]] = []
    for line in sorted(lines, key=lambda line: line.top + line.bottom):
        if rows:
            last = rows[-1][0]
            shared = min(last.bottom, line.bottom) - max(last.top, line.top)
            if shared > SAME_ROW * min(line.bottom - line.top, last.bottom - last.top):
                rows[-1].append(line)
                continue
        rows.append([line])
    joined = []
    for row in rows:
        row.sort(key=lambda line: line.left)
        top, bottom = min(line.top for line in row), max(line.bottom for line in row)
        cells = any(after.left - line.right > COLUMNS_APART * (bottom - top) for line, after in zip(row, row[1:]))
        joined.append(_Row(" ".join(line.text for line in row), row[0].left, top, max(line.right for line in row),
                           bottom, cells))
    return joined


def _first_word(text: str) -> str:
    """What had to fit on the line before: one Chinese character with the marks after it, or one word."""
    if not _wide(text[0]):
        return re.match(r"[^\s\u2e80-\uffff]*", text).group() or text[0]
    end = 1
    while end < len(text) and unicodedata.category(text[end]) in ("Po", "Pe", "Pf"):
        end += 1
    return text[:end]


def _wrapped(row: _Row, following: _Row, edge: float) -> bool:
    if ENDS_A_LINE.search(row.text) or BEGINS_A_LINE.match(following.text):
        return False
    unit = (row.right - row.left) / _units(row.text)
    return edge - row.right < (_units(_first_word(following.text)) + 1) * unit


def _join(text: str, following: str) -> str:
    if _wide(text[-1]) or _wide(following[0]):
        return text + following
    if re.search(r"[a-z]-$", text) and following[0].islower():
        return text[:-1] + following  # a word cut in two at the edge
    return f"{text} {following}"


def into_text(lines: list[Line]) -> str:
    """The text of the lines, as it was meant; "" for none."""
    rows = _rows(lines)
    blocks: list[list[_Row]] = []
    for row in rows:
        if blocks and row.top - blocks[-1][-1].bottom <= APART * (row.bottom - row.top):
            blocks[-1].append(row)
        else:
            blocks.append([row])
    edge = max((row.right for row in rows), default=0.0)
    written = []
    for block in blocks:
        wrapped = [_wrapped(row, following, edge) for row, following in zip(block, block[1:])]
        # Running text wraps at nearly every line; in code or a list only the longest line looks as if it did
        prose = sum(wrapped) * 2 > len(wrapped) and not any(row.cells for row in block)
        written.append(_prose(block, wrapped) if prose else _as_it_stands(block))
    return "\n".join(written)


def _prose(block: list[_Row], wrapped: list[bool]) -> str:
    text = block[0].text
    for row, joins in zip(block[1:], wrapped):
        text = _join(text, row.text) if joins else f"{text}\n{row.text}"
    return text


def _as_it_stands(block: list[_Row]) -> str:
    start = min(row.left for row in block)
    unit = sum(row.right - row.left for row in block) / sum(_units(row.text) for row in block)
    indents = [(row.left - start) / unit for row in block]
    return "\n".join(" " * (round(indent) if indent > INDENT else 0) + row.text for indent, row in zip(indents, block))
