"""Reading the text in a picture (docs/screen-lookup.md F2, and the URD's accuracy)."""

import time

import numpy as np
import pytest

from realtime_subtitles.lookup.lines_into_text import into_text
from realtime_subtitles.lookup.screen_reader import ScreenReader, boxes_of, characters, scaled
from realtime_subtitles.recognition import models
from tests.lookup.screen_samples import KINDS, LIGHT, drawn, share_right


@pytest.fixture(scope="module")
def reader():
    finder, letters = models.screen_models()
    folders = [models.model_dir(spec) for spec in (finder, letters)]
    if models.quick_check(finder, folders[0]) or models.quick_check(letters, folders[1]):
        pytest.skip("the models that read a screen are not in the data folder")
    return ScreenReader(finder.path_of(folders[0], "finder"), letters.path_of(folders[1], "reader"),
                        letters.path_of(folders[1], "characters"))


@pytest.mark.parametrize("kind, least", [("Kindle", 0.98), ("VS Code", 0.95), ("chat", 0.98)])
def test_each_kind_of_text_is_read_as_well_as_the_urd_asks_and_keeps_its_lines(qapp, reader, kind, least):
    shares = []
    for sample in KINDS[kind]:
        read = into_text(reader.read(drawn(*sample)))
        shares.append(share_right(sample[0], read))
        assert read.count("\n") == sample[0].count("\n"), read
    assert sum(shares) / len(shares) >= least, shares
    assert min(shares) >= 0.90, shares  # the average hides no text that went wrong altogether


def test_a_paragraph_is_read_within_a_second(qapp, reader):
    picture = drawn(" ".join(sample[0] for sample in KINDS["Kindle"][:1]) * 2, "Georgia", 18, 620, LIGHT)
    reader.read(picture)
    began = time.perf_counter()
    reader.read(picture)
    assert time.perf_counter() - began < 1.0


def test_a_long_box_is_made_smaller_for_the_finder_only(qapp, reader):
    picture = np.full((1400, 2400, 3), 255, np.uint8)
    words = drawn("The quick brown fox jumps over the lazy dog", "Segoe UI", 30, 900, LIGHT)
    picture[1200:1200 + words.shape[0], 1400:1400 + words.shape[1]] = words
    [line] = reader.read(picture)
    assert share_right("The quick brown fox jumps over the lazy dog", line.text) == 1.0
    assert 1380 < line.left < 1420 and 1200 < line.top < line.bottom < 1200 + words.shape[0]


@pytest.mark.parametrize("picture", [np.zeros((200, 300, 3), np.uint8), np.full((8, 8, 3), 255, np.uint8)])
def test_a_picture_without_text_gives_no_line(reader, picture):
    assert reader.read(picture) == []


def test_the_characters_are_read_from_the_publisher_s_file_whatever_way_they_are_quoted():
    settings = "PostProcess:\n  name: CTCLabelDecode\n  character_dict:\n  - 一\n  - ''''\n  - '\"'\n  - \\\n" \
               "  - \"\\x7F\"\n  - '0'\n  - \"\\u3000\"\nOther:\n  - no\n"
    assert characters(settings) == ["一", "'", '"', "\\", "\x7f", "0", "\u3000"]


def test_touching_parts_are_one_box_and_others_their_own():
    mask = np.zeros((9, 12), bool)
    mask[1:3, 1:4] = mask[2:5, 3:6] = True  # two that touch
    mask[1:5, 9] = mask[4, 7:10] = True  # a hook: its two ends meet in the last row
    mask[8, 0] = True
    assert sorted(boxes_of(mask)) == [(0, 8, 1, 9), (1, 1, 6, 5), (7, 1, 10, 5)]
    assert boxes_of(np.zeros((3, 3), bool)) == []


def test_scaling_keeps_a_flat_colour_and_averages_when_smaller():
    flat = np.full((10, 20, 3), 90, np.uint8)
    assert np.allclose(scaled(flat, 7, 33), 90) and scaled(flat, 7, 33).shape == (3, 33, 7)
    stripes = np.zeros((40, 40, 3), np.uint8)
    stripes[:, ::2] = 200
    assert np.abs(scaled(stripes, 10, 10)[:, :, 1:-1] - 100).max() < 2  # neither colour is lost


def test_settings_that_do_not_fit_the_reader_are_refused(reader, tmp_path):
    letters = models.screen_models()[1]
    short = tmp_path / "inference.yml"
    short.write_text("  character_dict:\n  - a\n", encoding="utf-8")
    finder = models.screen_models()[0]
    with pytest.raises(ValueError, match="characters"):
        ScreenReader(finder.path_of(models.model_dir(finder), "finder"), letters.path_of(models.model_dir(letters), "reader"), short)
