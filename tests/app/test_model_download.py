"""The first-run download of the speech model (PK3, RE5): its size first, every file checked."""

import hashlib
import io
import tarfile
from dataclasses import replace

import pytest

from realtime_subtitles.app import model_download
from realtime_subtitles.infra import pinned
from realtime_subtitles.recognition import models

CONTENT = {"encoder": b"e" * 600, "decoder": b"d" * 200, "joiner": b"j" * 150, "tokens": b"t" * 50}  # 1,000 bytes


def tiny_spec():
    """A Hugging Face model's entry with small files, pinned like the real ones."""
    files = tuple(models.ModelFile(role, f"remote/{role}.bin", f"{role}.bin", len(data), hashlib.sha256(data).hexdigest())
                  for role, data in CONTENT.items())
    return replace(models.load_model_spec("x-asr-zh-en-480ms"), files=files)


def packed(contents: dict[str, bytes]) -> bytes:
    """A .tar.bz2 with these files in a folder of its own, and one the app never asks for."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:bz2") as tar:
        for name, data in {"test_wavs/0.wav": b"w" * 30, **contents}.items():
            entry = tarfile.TarInfo(f"a-model/{name}")
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
    return out.getvalue()


ARCHIVE = packed({f"{role}.bin": data for role, data in CONTENT.items()})


def tiny_archived_spec(archive: bytes = ARCHIVE):
    """A model published as one release archive, with small files."""
    files = tuple(replace(file, remote_path=f"a-model/{file.local_name}") for file in tiny_spec().files)
    return replace(tiny_spec(), files=files, source="https://example.com/a-model.tar.bz2", archive_size=len(archive),
                   revision=f"archive sha256 {hashlib.sha256(archive).hexdigest()}")


class ArchiveServer:
    def __init__(self, archive: bytes = ARCHIVE):
        self.archive, self.requests = archive, []

    def __call__(self, url, offset):
        self.requests.append((url, offset))
        return io.BytesIO(self.archive[offset:]), offset


class FakeServer:
    def __init__(self, broken=()):
        self.broken, self.requests = broken, []

    def __call__(self, url, offset):
        self.requests.append((url.rsplit("/", 1)[-1], offset))
        role = url.rsplit("/", 1)[-1].removesuffix(".bin")
        data = CONTENT[role] if role not in self.broken else b"x" * len(CONTENT[role])
        return io.BytesIO(data[offset:]), offset


def plenty(folder):
    return 10**12


def test_the_plan_names_the_model_its_size_its_source_and_where_it_goes(tmp_path):
    plan = model_download.plan_download(tiny_spec(), tmp_path, free=plenty)
    assert plan.needed and plan.bytes_left == 1000 and plan.room
    assert plan.name == "X-ASR-zh-en, streaming, 480 ms chunks" and plan.folder == tmp_path
    assert plan.source == "https://huggingface.co/GilgameshWind/X-ASR-zh-en"


def test_the_real_models_are_downloads_of_134_and_682_mb(tmp_path):
    sizes = [model_download.plan_download(models.load_model_spec(key), tmp_path / key, free=plenty).bytes_left
             for key in ("x-asr-zh-en-480ms-int8", "nemotron-3.5-asr-streaming-0.6b-560ms")]
    assert [model_download.megabytes(size) for size in sizes] == ["134 MB", "682 MB"]


def test_files_already_in_place_and_parts_already_downloaded_are_not_counted_again(tmp_path):
    (tmp_path / "encoder.bin").write_bytes(CONTENT["encoder"])
    (tmp_path / f"decoder.bin{pinned.PART}").write_bytes(CONTENT["decoder"][:50])
    plan = model_download.plan_download(tiny_spec(), tmp_path, free=plenty)
    assert [file.name for file in plan.files] == ["decoder.bin", "joiner.bin", "tokens.bin"]
    assert plan.bytes_left == 400 - 50


def test_a_file_a_start_found_wrong_is_fetched_again_though_its_size_is_right(tmp_path):
    for role, data in CONTENT.items():
        (tmp_path / f"{role}.bin").write_bytes(data)
    assert not model_download.plan_download(tiny_spec(), tmp_path, free=plenty).needed
    plan = model_download.plan_download(tiny_spec(), tmp_path, failing={"joiner.bin"}, free=plenty)
    assert [file.name for file in plan.files] == ["joiner.bin"] and plan.bytes_left == 150


def test_a_disk_without_room_is_found_before_the_download_starts(tmp_path):
    plan = model_download.plan_download(tiny_spec(), tmp_path / "models" / "x", free=lambda folder: 999)
    assert not plan.room
    assert model_download.no_room(plan) == f"Not enough free space for the speech model in {tmp_path / 'models' / 'x'}: it needs 0 MB, and 0 MB is free."


def test_free_space_is_read_from_the_nearest_folder_that_exists(tmp_path):
    assert model_download.disk_free(tmp_path / "not" / "yet") > 0


def test_the_command_downloads_every_file_checks_it_and_exits_0(tmp_path):
    out = io.StringIO()
    assert model_download.download_command(tiny_spec(), tmp_path, out, FakeServer(), free=plenty) == 0
    assert models.check_files(tiny_spec(), tmp_path) == []
    text = out.getvalue()
    assert f"Downloading X-ASR-zh-en, streaming, 480 ms chunks (0 MB) from https://huggingface.co/GilgameshWind/X-ASR-zh-en into {tmp_path}" in text
    assert "100%" in text and text.rstrip().endswith("Done: every file matches its SHA-256 pin.")


def test_the_command_refuses_a_file_with_the_wrong_checksum_and_exits_1(tmp_path):
    out = io.StringIO()
    assert model_download.download_command(tiny_spec(), tmp_path, out, FakeServer(broken={"joiner"}), free=plenty) == 1
    assert "joiner.bin: SHA-256 does not match its pin" in out.getvalue()
    assert not (tmp_path / "joiner.bin").exists() and not (tmp_path / f"joiner.bin{pinned.PART}").exists()
    assert "Run the same command again" in out.getvalue()


def test_the_command_with_everything_in_place_downloads_nothing(tmp_path):
    for role, data in CONTENT.items():
        (tmp_path / f"{role}.bin").write_bytes(data)
    out, server = io.StringIO(), FakeServer()
    assert model_download.download_command(tiny_spec(), tmp_path, out, server, free=plenty) == 0
    assert server.requests == [] and "in place and checked" in out.getvalue()


def test_the_command_finds_a_same_size_file_with_wrong_bytes_and_fetches_it_again(tmp_path):
    for role, data in CONTENT.items():
        (tmp_path / f"{role}.bin").write_bytes(data if role != "tokens" else b"x" * 50)
    out, server = io.StringIO(), FakeServer()
    assert model_download.download_command(tiny_spec(), tmp_path, out, server, free=plenty) == 0
    assert server.requests == [("tokens.bin", 0)]


def test_the_command_stops_before_downloading_when_the_disk_has_no_room(tmp_path):
    out, server = io.StringIO(), FakeServer()
    assert model_download.download_command(tiny_spec(), tmp_path, out, server, free=lambda folder: 10) == 1
    assert server.requests == [] and "Not enough free space" in out.getvalue()


class Flaky(FakeServer):
    """Drops the first connections, as a proxy can, then answers."""

    def __init__(self, drops):
        super().__init__()
        self.drops = drops

    def __call__(self, url, offset):
        if self.drops:
            self.drops -= 1
            self.requests.append(("dropped", offset))
            raise ConnectionResetError("connection reset")
        return super().__call__(url, offset)


def test_a_dropped_connection_is_tried_again_by_itself_before_anyone_is_asked(tmp_path):
    plan = model_download.plan_download(tiny_spec(), tmp_path, free=plenty)
    assert model_download.run(plan, Flaky(drops=2), pause=lambda seconds: None) == []
    assert models.check_files(tiny_spec(), tmp_path) == []


def test_after_three_tries_the_network_failure_is_reported(tmp_path):
    plan = model_download.plan_download(tiny_spec(), tmp_path, free=plenty)
    server = Flaky(drops=99)
    left = model_download.run(plan, server, pause=lambda seconds: None)
    assert len(left) == 4 and all("connection reset" in problem for problem in left)
    assert len(server.requests) == 3 * 4


def test_a_wrong_checksum_is_not_tried_again_by_itself(tmp_path):
    plan = model_download.plan_download(tiny_spec(), tmp_path, free=plenty)
    server = FakeServer(broken={"joiner"})
    left = model_download.run(plan, server, pause=lambda seconds: None)
    assert left == ["joiner.bin: SHA-256 does not match its pin"]
    assert [name for name, _ in server.requests].count("joiner.bin") == 1


def test_progress_counts_over_the_whole_model_and_never_goes_back_across_tries(tmp_path):
    plan = model_download.plan_download(tiny_spec(), tmp_path, free=plenty)

    class DropsTheJoinerOnce(FakeServer):
        dropped = False

        def __call__(self, url, offset):
            if url.endswith("joiner.bin") and not self.dropped:
                self.dropped = True
                raise ConnectionResetError("connection reset")
            return super().__call__(url, offset)

    seen = []
    assert model_download.run(plan, DropsTheJoinerOnce(), progress=lambda done, total: seen.append((done, total)),
                              pause=lambda seconds: None) == []
    assert {total for _, total in seen} == {1000} and seen[-1] == (1000, 1000)
    assert [done for done, _ in seen] == sorted(done for done, _ in seen)


def test_a_drive_that_is_not_there_reads_as_no_free_space_instead_of_failing(monkeypatch, tmp_path):
    def gone(path):
        raise FileNotFoundError(path)

    monkeypatch.setattr(model_download.shutil, "disk_usage", gone)
    assert model_download.disk_free(tmp_path) == 0


# A model published as one release archive (issue #2: the small X-ASR)


def test_a_model_in_an_archive_is_downloaded_unpacked_checked_and_the_archive_removed(tmp_path):
    plan = model_download.plan_download(tiny_archived_spec(), tmp_path, free=plenty)
    assert plan.needed and plan.bytes_left == len(ARCHIVE)
    unpacking = []
    assert model_download.run(plan, ArchiveServer(), unpacking=lambda: unpacking.append(True)) == []
    assert models.check_files(tiny_archived_spec(), tmp_path) == [] and unpacking == [True]
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(f"{role}.bin" for role in CONTENT)  # nothing else
    assert not model_download.plan_download(tiny_archived_spec(), tmp_path, free=plenty).needed


def test_an_archive_with_a_wrong_checksum_is_refused_before_it_is_opened(tmp_path):
    plan = model_download.plan_download(tiny_archived_spec(), tmp_path, free=plenty)
    wrong = bytes([ARCHIVE[0] ^ 1]) + ARCHIVE[1:]
    assert model_download.run(plan, ArchiveServer(wrong)) == ["a-model.tar.bz2: SHA-256 does not match its pin"]
    assert list(tmp_path.iterdir()) == []


def test_a_file_in_the_archive_that_does_not_match_its_own_pin_is_refused(tmp_path):
    archive = packed({f"{role}.bin": data if role != "joiner" else b"x" * 150 for role, data in CONTENT.items()})
    plan = model_download.plan_download(tiny_archived_spec(archive), tmp_path, free=plenty)
    assert model_download.run(plan, ArchiveServer(archive)) == ["joiner.bin: SHA-256 does not match its pin"]
    assert not (tmp_path / "joiner.bin").exists() and (tmp_path / "encoder.bin").exists()


def test_a_file_the_archive_does_not_hold_is_named(tmp_path):
    archive = packed({f"{role}.bin": data for role, data in CONTENT.items() if role != "tokens"})
    plan = model_download.plan_download(tiny_archived_spec(archive), tmp_path, free=plenty)
    assert model_download.run(plan, ArchiveServer(archive)) == ["tokens.bin: missing"]


def test_a_stop_while_unpacking_keeps_the_archive_so_nothing_is_downloaded_twice(tmp_path):
    plan, server, stop = model_download.plan_download(tiny_archived_spec(), tmp_path, free=plenty), ArchiveServer(), []
    with pytest.raises(pinned.Cancelled):
        model_download.run(plan, server, unpacking=lambda: stop.append(True), cancelled=lambda: bool(stop))
    again = model_download.plan_download(tiny_archived_spec(), tmp_path, free=plenty)
    assert again.needed and again.bytes_left == 0
    assert model_download.run(again, server) == [] and len(server.requests) == 1


def test_the_room_an_archive_needs_is_for_itself_and_for_what_is_in_it(tmp_path):
    enough = len(ARCHIVE) + 1000
    assert model_download.plan_download(tiny_archived_spec(), tmp_path, free=lambda folder: enough).room
    assert not model_download.plan_download(tiny_archived_spec(), tmp_path, free=lambda folder: enough - 1).room


def test_the_command_downloads_a_model_in_an_archive_too(tmp_path):
    out = io.StringIO()
    assert model_download.download_command(tiny_archived_spec(), tmp_path, out, ArchiveServer(), free=plenty) == 0
    assert model_download.download_command(tiny_archived_spec(), tmp_path, out, ArchiveServer(), free=plenty) == 0
    assert "Unpacking" in out.getvalue() and "in place and checked" in out.getvalue()


def test_the_folder_of_the_model_this_one_replaces_is_found_with_its_size(monkeypatch, tmp_path):
    """The app never deletes it; the window says it may go (issue #2, PRD F5)."""
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    assert model_download.replaced(models.load_model_spec()) is None
    old = models.model_dir(models.load_model_spec("x-asr-zh-en-480ms"))
    old.mkdir(parents=True)
    (old / "encoder-480ms.onnx").write_bytes(b"x" * 2_000_000)
    assert model_download.replaced(models.load_model_spec()) == (old, 2_000_000)


VAD = b"v" * 70


def with_voice_detector(monkeypatch, tmp_path):
    """The tiny model as a re-read one: its helper, the voice detector, is a tiny model of its own."""
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    helper = replace(models.load_model_spec("silero-vad"), source="https://example.com/vad.bin",
                     files=(models.ModelFile("model", "vad.bin", "vad.bin", len(VAD), hashlib.sha256(VAD).hexdigest()),))
    main = replace(tiny_spec(), vad=helper.key)
    monkeypatch.setattr(models, "with_helpers", lambda spec: [spec, helper] if spec.vad else [spec])
    return main, models.model_dir(helper)


class ServerWithVoiceDetector(FakeServer):
    def __call__(self, url, offset):
        if url.endswith("/vad.bin"):
            self.requests.append(("vad.bin", offset))
            return io.BytesIO(VAD[offset:]), offset
        return super().__call__(url, offset)


def test_a_re_read_model_s_download_fetches_its_voice_detector_first_into_its_own_folder(monkeypatch, tmp_path):
    main, helper_folder = with_voice_detector(monkeypatch, tmp_path)
    plan = model_download.plan_download(main, tmp_path / "main", free=plenty)
    assert plan.needed and plan.bytes_left == 1000 + len(VAD) and plan.name == main.name

    server, seen = ServerWithVoiceDetector(), []
    assert model_download.run(plan, server, progress=lambda done, total: seen.append((done, total))) == []
    assert server.requests[0] == ("vad.bin", 0) and (helper_folder / "vad.bin").read_bytes() == VAD
    assert models.check_files(main, tmp_path / "main") == []
    assert {total for _, total in seen} == {1000 + len(VAD)} and seen[-1] == (1070, 1070)
    assert [done for done, _ in seen] == sorted(done for done, _ in seen)


def test_a_re_read_model_in_place_still_needs_its_missing_voice_detector(monkeypatch, tmp_path):
    main, helper_folder = with_voice_detector(monkeypatch, tmp_path)
    model_download.run(model_download.plan_download(main, tmp_path / "main", free=plenty), ServerWithVoiceDetector())
    (helper_folder / "vad.bin").unlink()
    plan = model_download.plan_download(main, tmp_path / "main", free=plenty)
    assert plan.needed and plan.files == () and plan.bytes_left == len(VAD)
    assert model_download.run(plan, ServerWithVoiceDetector()) == [] and (helper_folder / "vad.bin").is_file()
    assert not model_download.plan_download(main, tmp_path / "main", free=plenty).needed


def test_the_re_read_models_are_downloads_of_240_and_489_mb_with_their_voice_detector(monkeypatch, tmp_path):
    monkeypatch.setenv("RTS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))  # not this user's own choice of folder
    sizes = [model_download.plan_download(models.load_model_spec(key), free=plenty).bytes_left
             for key in ("sense-voice-small-2024-07-17", "parakeet-tdt-0.6b-v3-int8")]
    assert [model_download.megabytes(size) for size in sizes] == ["240 MB", "489 MB"]
