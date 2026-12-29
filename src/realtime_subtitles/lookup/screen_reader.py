"""Reads the text in a picture of the screen, on this PC (docs/screen-lookup.md F2).

Two small models: the finder marks where text is, the reader turns each line
into characters (PP-OCRv6; their settings are read from the publisher's own
files). They are run directly with ONNX Runtime: pictures of a screen are
upright, so the steps around them are short.

A picture is an array of rows of blue-green-red pixels, its own copy: pixels
still owned by a window's picture are freed with it, and reading them then
ends the process (seen in the trial, 2026-12-29).
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

FINDER_SIDE = 960  # pixels: a longer picture is scaled down to this for the finder; the reader sees it as it is
FINDER_STEP = 32  # the finder takes sides in steps of this
# The finder's settings (inference.yml of PP-OCRv6_tiny_det_onnx, read 2026-12-29)
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
SPREAD = np.array([0.229, 0.224, 0.225], np.float32)
TEXT_FROM = 0.2  # a pixel this sure is text
LINE_FROM = 0.4  # a part whose text pixels are this sure, on average, is a line
GROW = 1.4  # the finder marks a line's core; this gives its edges back
SMALLEST = 3  # finder pixels: anything smaller is dust
READER_HEIGHT = 48  # pixels: every line is scaled to this height (inference.yml of PP-OCRv6_small_rec_onnx)
THREADS = 4


@dataclass(frozen=True)
class Line:
    """A piece of text and where it stands in the picture, in pixels."""

    text: str
    left: float
    top: float
    right: float
    bottom: float


def characters(settings: str) -> list[str]:
    """The reader's characters, in its order, from the text of its settings file: one "- x" a line."""
    _, _, listed = settings.partition("character_dict:")
    found = []
    for row in listed.lstrip("\n").split("\n"):
        mark, dash, value = row.partition("- ")
        if not dash or mark.strip():
            break
        if value.startswith("'"):
            value = value[1:-1].replace("''", "'")
        elif value.startswith('"'):
            value = value[1:-1].encode("ascii").decode("unicode_escape")
        found.append(value)
    return found


def _resized(pixels: np.ndarray, wanted: int) -> np.ndarray:
    """The rows of pixels, blended into wanted ones: linear, and averaged when it gets smaller."""
    size = pixels.shape[0]
    step = size / wanted
    reach = max(1.0, step)
    middles = (np.arange(wanted) + 0.5) * step - 0.5
    near = np.floor(middles - reach).astype(np.int64)[:, None] + np.arange(1, int(np.ceil(2 * reach)) + 1)
    weights = np.clip(1.0 - np.abs(near - middles[:, None]) / reach, 0.0, None) * ((near >= 0) & (near < size))
    weights = (weights / weights.sum(axis=1, keepdims=True)).astype(np.float32)
    near = near.clip(0, size - 1)
    # One neighbour at a time, never a matrix product: its threads and the models' hold each other up
    blended = pixels[near[:, 0]] * weights[:, 0].reshape(-1, 1, 1)
    for tap in range(1, near.shape[1]):
        blended += pixels[near[:, tap]] * weights[:, tap].reshape(-1, 1, 1)
    return blended


def scaled(picture: np.ndarray, width: int, height: int) -> np.ndarray:
    """The picture at another size, as floats, colours first: what a model takes."""
    rows = _resized(picture.astype(np.float32), height)
    return _resized(rows.transpose(1, 0, 2), width).transpose(2, 1, 0)


def boxes_of(mask: np.ndarray) -> list[tuple[int, int, int, int]]:
    """The box (left, top, right, bottom) around each connected part of a mask."""
    parent: list[int] = []
    boxes: list[list[int]] = []

    def first(part: int) -> int:
        while parent[part] != part:
            parent[part] = parent[parent[part]]
            part = parent[part]
        return part

    above: list[tuple[int, int, int]] = []
    edges = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    for y in np.flatnonzero(np.pad(mask.any(axis=1), (0, 1)) | np.pad(mask.any(axis=1), (1, 0))).tolist():
        if y == mask.shape[0]:
            break
        turns = np.flatnonzero(edges[y]).tolist()
        row = []
        for start, end in zip(turns[::2], turns[1::2]):
            part = len(parent)
            parent.append(part)
            boxes.append([start, y, end, y + 1])
            for left, right, other in above:
                if left <= end and right >= start and first(other) != first(part):
                    kept, joined = boxes[first(part)], boxes[first(other)]
                    parent[first(other)] = first(part)
                    kept[:] = [min(kept[0], joined[0]), min(kept[1], joined[1]),
                               max(kept[2], joined[2]), max(kept[3], joined[3])]
            row.append((start, end, part))
        above = row
    return [tuple(box) for part, box in enumerate(boxes) if parent[part] == part]


class ScreenReader:
    """The two models, loaded; let go of it to free their memory (about 115 MB)."""

    def __init__(self, finder: Path, reader: Path, reader_settings: Path):
        import onnxruntime  # only when a screen is read

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = THREADS
        options.log_severity_level = 3  # errors only: its warnings are about the model's own shape
        self._finder, self._reader = (onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
                                      for path in (finder, reader))
        # The reader's answer 0 is "nothing here", and its last one a space
        self._characters = ["", *characters(reader_settings.read_text(encoding="utf-8")), " "]
        answers = self._reader.get_outputs()[0].shape[-1]
        if answers != len(self._characters):
            raise ValueError(f"the reader knows {answers} characters, its settings list {len(self._characters)}")

    def read(self, picture: np.ndarray) -> list[Line]:
        """Every piece of text found, in no order; none for a picture without text."""
        lines = []
        for left, top, right, bottom in self._find(picture):
            text = self._read_line(picture[int(top):int(np.ceil(bottom)), int(left):int(np.ceil(right))])
            if text.strip():
                lines.append(Line(text.strip(), left, top, right, bottom))
        return lines

    def _find(self, picture: np.ndarray) -> list[tuple[float, float, float, float]]:
        height, width = picture.shape[:2]
        scale = min(1.0, FINDER_SIDE / max(width, height))
        small = [max(FINDER_STEP, round(side * scale / FINDER_STEP) * FINDER_STEP) for side in (width, height)]
        seen = (scaled(picture, *small) / 255.0 - MEAN[:, None, None]) / SPREAD[:, None, None]
        sure = self._finder.run(None, {self._finder.get_inputs()[0].name: seen[None]})[0][0, 0]
        across, down = width / small[0], height / small[1]
        found = []
        for left, top, right, bottom in boxes_of(sure > TEXT_FROM):
            wide, high = right - left, bottom - top
            part = sure[top:bottom, left:right]
            if min(wide, high) < SMALLEST or part[part > TEXT_FROM].mean() < LINE_FROM:
                continue
            edge = wide * high * GROW / (2 * (wide + high))
            found.append((max(0.0, (left - edge) * across), max(0.0, (top - edge) * down),
                          min(float(width), (right + edge) * across), min(float(height), (bottom + edge) * down)))
        return found

    def _read_line(self, line: np.ndarray) -> str:
        width = max(READER_HEIGHT // 3, round(line.shape[1] * READER_HEIGHT / line.shape[0]))
        seen = scaled(line, width, READER_HEIGHT) / 127.5 - 1.0
        best = self._reader.run(None, {self._reader.get_inputs()[0].name: seen[None]})[0][0].argmax(axis=1)
        new = np.concatenate([[True], best[1:] != best[:-1]])  # the same answer twice in a row is one character
        return "".join(self._characters[answer] for answer in best[new & (best != 0)])
