"""An installer is kept and run only when it is whole and ours (updates/fetch.py, updates/install.py)."""

import io
import os
from pathlib import Path

import pytest

from realtime_subtitles.infra.pinned import Cancelled
from realtime_subtitles.lookup.cards import Cards
from realtime_subtitles.updates import install, signature
from realtime_subtitles.updates.fetch import ROOM, NotUsable, check_again, fetch
from realtime_subtitles.updates.releases import LIST, read_list
from tests.updates.made_up import KEY, GitHub, installer
from tests.updates.signing import MadeUpKey


@pytest.fixture(autouse=True)
def made_up_key(monkeypatch):
    monkeypatch.setattr(signature, "KEYS", (KEY.public,))


def get(github, folder, version="0.7.0", free=10**12, cancelled=lambda: False, opener=None):
    release = next(one for one in read_list(github.ask(LIST)) if one.version == version)
    return release, fetch(release, folder, lambda done, total: None, cancelled, opener or github.open, github.ask,
                          pause=lambda seconds: None, free=lambda folder: free)


def test_a_signed_whole_installer_is_kept_and_passes_again_before_it_runs(tmp_path):
    release, path = get(GitHub("0.7.0"), tmp_path)
    assert path.read_bytes() == installer("0.7.0")
    check_again(release, tmp_path)


def test_a_wrong_signature_stops_it_before_anything_is_downloaded(tmp_path):
    stranger, renamed = GitHub("0.7.0", key=MadeUpKey()), GitHub("0.7.0", "0.8.0")
    ask = renamed.ask
    renamed.ask = lambda url, most=0: ask(url.replace("0.7.0", "0.8.0"), most) if url.endswith(".sig") else ask(url, most)
    for github in (stranger, renamed):
        with pytest.raises(NotUsable, match="not signed with a key this app knows"):
            get(github, tmp_path)
        assert not any(url.endswith(".exe") for url in github.asked) and not list(tmp_path.iterdir())


def test_one_changed_byte_is_deleted_and_never_kept(tmp_path):
    changed = b"X" + installer("0.7.0")[1:]
    with pytest.raises(NotUsable, match="deleted and not run"):
        get(GitHub("0.7.0"), tmp_path, opener=lambda url, offset=0: (io.BytesIO(changed[offset:]), offset))
    assert not list(tmp_path.glob("*.exe*"))


def test_a_file_changed_while_it_waited_is_deleted_and_not_run(tmp_path):
    release, path = get(GitHub("0.7.0"), tmp_path)
    path.write_bytes(b"X" + installer("0.7.0")[1:])
    with pytest.raises(NotUsable):
        check_again(release, tmp_path)
    assert not path.exists()
    with pytest.raises(NotUsable):  # gone altogether
        check_again(release, tmp_path)


def test_no_internet_and_no_room_are_told_in_words(tmp_path):
    github = GitHub("0.7.0")
    release = read_list(github.ask(LIST))[0]
    for url in (release.url, release.signature_url):
        github.broken = {url: OSError("no route")}
        with pytest.raises(NotUsable, match="internet connection.*no route"):
            get(github, tmp_path)
    github.broken = {}
    with pytest.raises(NotUsable, match="Not enough free space"):
        get(github, tmp_path, free=ROOM * release.size - 1)


def test_a_stopped_download_goes_on_from_there(tmp_path):
    half, github = len(installer("0.7.0")) // 2, GitHub("0.7.0")
    (tmp_path / "EasyAcross-Setup-0.7.0.exe.part").write_bytes(installer("0.7.0")[:half])
    with pytest.raises(Cancelled):
        get(github, tmp_path, cancelled=lambda: True)
    starts = []
    get(github, tmp_path, opener=lambda url, offset=0: starts.append(offset) or github.open(url, offset))
    assert starts == [half]


def test_the_installer_is_started_with_the_program_to_open_again(monkeypatch, tmp_path):
    started = []
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path / "a b"))
    monkeypatch.setattr(install.subprocess, "Popen", lambda command, **how: started.append((command, how)))
    monkeypatch.setattr(install.sys, "executable", r"C:\Program Files x\EasyAcross.exe")
    install.start("0.7.0")
    (command, how), = started
    assert command[0] == str(tmp_path / "a b" / "updates" / "EasyAcross-Setup-0.7.0.exe")
    assert r"/REOPEN=C:\Program Files x\EasyAcross.exe" in command and "/SILENT" in command and "/NORESTART" in command
    assert how["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1" and how["env"]["PATH"] == os.environ["PATH"]


def test_run_from_source_there_is_no_version_to_update():
    assert install.own_version() == ""


def test_the_copy_before_going_back_is_one_and_forgetting_the_cards_empties_it(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    beside = tmp_path / "RealtimeSubtitles"
    cards = Cards(beside)
    cards.star("ubiquitous", "无处不在")
    (beside / "settings.json").write_text("{}", encoding="utf-8")
    place = install.copy_before_going_back()
    (place / "old.txt").write_text("an earlier copy's", encoding="utf-8")
    assert install.copy_before_going_back() == place == beside / "before-going-back"
    assert sorted(file.name for file in place.iterdir()) == ["lookup_cards.json", "settings.json"]
    cards.forget_all()
    assert not any("ubiquitous" in file.read_text(encoding="utf-8") for file in beside.rglob("*") if file.is_file())


def test_the_installer_script_knows_the_switch_and_the_event_the_app_uses():
    from realtime_subtitles.app import one_copy

    script = (Path(__file__).resolve().parents[2] / "packaging" / "realtime_subtitles.iss").read_text(encoding="utf-8")
    source = Path(one_copy.__file__).read_text(encoding="utf-8")
    assert "{param:REOPEN|}" in script
    assert r"Local\EasyAcross-one-copy" in script and "EasyAcross-one-copy" in source
