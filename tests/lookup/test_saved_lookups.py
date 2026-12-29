"""Earlier days' lookups, read back from the daily files (docs/lookup-study.md F1)."""

import time
from datetime import date, datetime, timedelta

from realtime_subtitles.lookup.saved_lookups import FIRST, SavedLookups, entries_of
from realtime_subtitles.output.lookups_file import LookupsFile

START = datetime(2026, 12, 30, 9, 0, 0, 500)


def saved(folder, at, *pairs, hidden=()):
    for number, (text, translation) in enumerate(pairs):
        LookupsFile(folder, now=lambda: at + timedelta(minutes=number)).add(folder, text, translation, hidden)


def test_what_the_lookups_file_wrote_comes_back_newest_first_with_its_languages(tmp_path):
    saved(tmp_path, datetime(2026, 12, 28, 23, 59), ("a lighthouse\nby the sea", "海边的灯塔"))
    saved(tmp_path, datetime(2026, 12, 29, 8, 0), ("first", "第一"), ("第二", "second"))
    got = SavedLookups(START).read([tmp_path])
    assert [(one.time, one.text, one.translation, one.language, one.into) for one in got] == [
        (datetime(2026, 12, 29, 8, 1), "第二", "second", "zh-Hans", "en"),
        (datetime(2026, 12, 29, 8, 0), "first", "第一", "en", "zh-Hans"),
        (datetime(2026, 12, 28, 23, 59), "a lighthouse by the sea", "海边的灯塔", "en", "zh-Hans")]


def test_this_run_s_lookups_are_left_to_the_memory(tmp_path):
    saved(tmp_path, datetime(2026, 12, 30, 8, 59, 59), ("before the start", "启动前"))
    saved(tmp_path, datetime(2026, 12, 30, 9, 0, 0), ("of this run", "本次"))
    assert [one.text for one in SavedLookups(START).read([tmp_path])] == ["before the start"]


def test_both_folders_are_read_and_a_missing_one_is_no_trouble(tmp_path):
    chosen, default = tmp_path / "chosen", tmp_path / "default"
    chosen.mkdir()
    default.mkdir()
    saved(chosen, datetime(2026, 12, 29, 10), ("chosen", "选"))
    saved(default, datetime(2026, 12, 29, 11), ("default", "默"))
    (chosen / "lookups_2026-13-45.txt").write_text("no day", encoding="utf-8")
    (chosen / "2026-12-29_10-00.txt").write_text("a transcript", encoding="utf-8")
    got = SavedLookups(START).read([chosen, tmp_path / "gone", default, chosen])
    assert [one.text for one in got] == ["default", "chosen"]


def test_a_file_edited_by_hand_shows_what_can_be_read():
    text = ("my own note\n\n08:00:00\nfirst\n第一\n\n08:01:00\nits translation was deleted\n\n25:61:00\nno time\n无\n\n"
            "08:02:00\nsecond\n第二\n\nmore notes\n08:03:00\nthe last, with no empty line\n最后")
    assert [one.text for one in entries_of(text, date(2026, 12, 29))] == ["first", "second", "the last, with no empty line"]


def test_a_text_that_looks_like_a_time_stays_a_text():
    text = "08:00:00\n12:30:00\n十二点半\n\n08:01:00\nnext\n下一个\n\n"
    assert [one.text for one in entries_of(text, date(2026, 12, 29))] == ["12:30:00", "next"]


def test_a_file_is_read_again_only_after_a_change_and_never_written(tmp_path, monkeypatch):
    saved(tmp_path, datetime(2026, 12, 28, 8), ("old", "旧"))
    saved(tmp_path, datetime(2026, 12, 29, 8), ("new", "新"))
    before = {path: path.read_bytes() for path in tmp_path.iterdir()}
    opened, real = [], type(tmp_path).read_text
    monkeypatch.setattr(type(tmp_path), "read_text", lambda path, **how: opened.append(path.name) or real(path, **how))
    lookups = SavedLookups(START)
    lookups.read([tmp_path])
    assert len(lookups.read([tmp_path])) == 2 and opened == ["lookups_2026-12-29.txt", "lookups_2026-12-28.txt"]
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == before
    saved(tmp_path, datetime(2026, 12, 28, 9), ("added", "加"))
    assert [one.text for one in lookups.read([tmp_path])] == ["new", "added", "old"] and len(opened) == 3
    (tmp_path / "lookups_2026-12-28.txt").unlink()  # the user deletes a day
    assert [one.text for one in lookups.read([tmp_path])] == ["new"]


def test_ten_thousand_lookups_come_in_time_the_newest_first(tmp_path):
    """URD: the search is over them all, and the window does not wait."""
    day = date(2026, 12, 29)
    for back in range(365):
        entries = "".join(f"{8 + n // 60:02}:{n % 60:02}:00\nthe lighthouse {back} {n}\n灯塔 {n}\n\n" for n in range(28))
        (tmp_path / f"lookups_{day - timedelta(days=back)}.txt").write_text(entries, encoding="utf-8", newline="\n")
    early, lookups = [], SavedLookups(START)
    assert len(lookups.read([tmp_path], early.append)) == 365 * 28
    [first] = early
    assert FIRST <= len(first) < 2 * FIRST and first[0].time.date() == day
    began = time.perf_counter()
    lookups.read([tmp_path])
    assert time.perf_counter() - began < 1.0
