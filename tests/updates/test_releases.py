"""Which releases count as versions, and what they say is new (updates/releases.py, updates/kept.py)."""

import json
from datetime import date

import pytest

from realtime_subtitles.updates.kept import FILE, Kept, offered, time_to_check
from realtime_subtitles.updates.releases import read_list, whats_new
from tests.updates.made_up import NOTES, GitHub, entry

DAY = date(2027, 1, 12)


def versions(*entries):
    return [release.version for release in read_list(json.dumps(list(entries)).encode())]


def test_the_versions_come_newest_first_as_numbers_and_the_test_recording_is_none():
    found = read_list(GitHub("0.9.0", "0.10.0", "0.6.0").ask("https://api.github.com/repos/Josh-Chung/easyacross/releases?per_page=100"))
    assert [release.version for release in found] == ["0.10.0", "0.9.0", "0.6.0"]
    assert found[0].day == DAY and found[0].url == (
        "https://github.com/Josh-Chung/easyacross/releases/download/v0.10.0/EasyAcross-Setup-0.10.0.exe")


@pytest.mark.parametrize("changes", [
    {"draft": True}, {"prerelease": True}, {"tag_name": "v0.7"}, {"tag_name": "0.7.0"}, {"tag_name": None},
    {"tag_name": "v0.7.0/../x"}, {"published_at": None}, {"assets": None}, {"assets": entry("0.7.0")["assets"][:1]},
    {"assets": entry("0.7.1")["assets"]}, {"assets": [{**entry("0.7.0")["assets"][0], "digest": None}, entry("0.7.0")["assets"][1]]},
    {"assets": [{**entry("0.7.0")["assets"][0], "size": "9"}, entry("0.7.0")["assets"][1]]}])
def test_a_release_without_what_an_update_needs_is_left_out(changes):
    assert versions(entry("0.7.0")) == ["0.7.0"]
    assert versions(entry("0.7.0", **changes), entry("0.6.0")) == ["0.6.0"]


def test_versions_before_the_updater_are_left_out():
    assert versions(entry("0.5.0"), entry("0.5.9"), entry("0.6.0")) == ["0.6.0"]


@pytest.mark.parametrize("answer", [b"", b"<html>", b'{"message": "API rate limit exceeded"}', b"[1]"])
def test_another_answer_is_a_failed_check(answer):
    with pytest.raises(ValueError):
        read_list(answer)


def test_what_is_new_is_that_part_only_in_its_language_as_plain_text():
    notes = NOTES.replace("{v}", "7")
    english = whats_new(notes, chinese=False)
    assert english == "• Faster 7. Click Start, or see the guide.\nA detail\nMore words"
    assert whats_new(notes, chinese=True) == "• 更快 7。 点击 开始。"
    assert whats_new(notes.replace("\n", "\r\n").replace("What's", "What’s"), chinese=False) == english
    assert whats_new("Nothing here", chinese=False) == whats_new("", chinese=True) == ""


def test_the_newest_version_is_offered_unless_skipped_or_not_newer_than_one_gone_back_from(tmp_path):
    kept, found = Kept(tmp_path), read_list(json.dumps([entry(v) for v in ("0.6.0", "0.7.0", "0.8.0")]).encode())
    assert offered(found, "0.6.0", kept).version == "0.8.0"
    assert offered(found, "0.8.0", kept) is offered(found, "0.9.0", kept) is offered([], "0.6.0", kept) is None
    kept.keep(skipped="0.8.0")
    assert offered(found, "0.6.0", kept) is None  # not 0.7.0 instead: that one is older news
    kept.keep(skipped="0.7.0")
    assert offered(found, "0.6.0", kept).version == "0.8.0"
    kept.keep(skipped="", left="0.8.0")
    assert offered(found, "0.7.0", kept) is None
    kept.keep(left="0.7.0")
    assert offered(found, "0.6.0", kept).version == "0.8.0"


def test_a_check_a_day_with_the_switch_on():
    assert time_to_check(True, None, DAY) and time_to_check(True, date(2027, 1, 11), DAY)
    assert not time_to_check(True, DAY, DAY) and not time_to_check(False, None, DAY)


@pytest.mark.parametrize("damage", ["", "[]", '{"checked": 5, "told": "../x", "skipped": ["0.7.0"]}'])
def test_a_damaged_file_only_forgets(tmp_path, damage):
    (tmp_path / FILE).write_text(damage, encoding="utf-8")
    kept = Kept(tmp_path)
    assert kept.checked() is None and kept.version("told") == kept.version("skipped") == "" and kept.releases() == []
    kept.keep(told="0.7.0", checked="2027-01-12")
    assert Kept(tmp_path).version("told") == "0.7.0" and Kept(tmp_path).checked() == DAY
