"""The released versions, from GitHub's public list (docs/app-updates.md F1, F6).

One request, with nothing in it but the address and the app's name. A version
is a release tagged v and three numbers, from 0.6.0 on -- the first that can
update itself -- that holds its installer and the installer's signature under
their exact names, at this project's own address. Whatever else is there, the
test recording's release too, is left out.
"""

import json
import re
import urllib.request
from dataclasses import dataclass
from datetime import date

from realtime_subtitles.infra.pinned import READ_SECONDS, windows_check
from realtime_subtitles.updates.signature import SUFFIX

LIST = "https://api.github.com/repos/Josh-Chung/easyacross/releases?per_page=100"
DOWNLOADS = "https://github.com/Josh-Chung/easyacross/releases/download/"
PAGE = "https://github.com/Josh-Chung/easyacross/releases/tag/v"
FIRST = (0, 6, 0)
MOST_BYTES = 4_000_000
_TAG = re.compile(r"v(\d{1,4}\.\d{1,4}\.\d{1,4})")
_SHA256 = re.compile(r"sha256:([0-9a-f]{64})")
_WHATS_NEW, _CHINESE, _CHINESE_NEW = "What's new", "中文说明", "新变化"  # the headings every release's notes have


def numbers(version: str) -> tuple[int, ...]:
    """0.10.0 is newer than 0.9.0."""
    return tuple(int(part) for part in version.split("."))


def installer_name(version: str) -> str:
    return f"EasyAcross-Setup-{version}.exe"


@dataclass(frozen=True)
class Release:
    version: str
    day: date
    notes: str
    size: int
    sha256: str

    @property
    def installer(self) -> str:
        return installer_name(self.version)

    @property
    def url(self) -> str:
        return f"{DOWNLOADS}v{self.version}/{self.installer}"

    @property
    def signature_url(self) -> str:
        return self.url + SUFFIX

    @property
    def page(self) -> str:
        return PAGE + self.version

    def newer_than(self, version: str) -> bool:
        return numbers(self.version) > numbers(version)


def ask(url: str, most: int = MOST_BYTES) -> bytes:
    """The answer at this address; raises OSError, also for an answer longer than most."""
    request = urllib.request.Request(url, headers={"User-Agent": "EasyAcross"})
    with urllib.request.urlopen(request, timeout=READ_SECONDS, context=windows_check()) as response:
        answer = response.read(most + 1)
    if len(answer) > most:
        raise OSError("the answer is too long")
    return answer


def read_list(answer: bytes) -> list[Release]:
    """The versions in GitHub's answer, the newest first; raises ValueError when it is no such list."""
    entries = json.loads(answer)
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError("not a list of releases")
    found = [release for entry in entries if (release := _release(entry))]
    return sorted(found, key=lambda release: numbers(release.version), reverse=True)


def _release(entry: dict) -> Release | None:
    tag = _TAG.fullmatch(str(entry.get("tag_name")))
    if tag is None or numbers(tag[1]) < FIRST or entry.get("draft") or entry.get("prerelease"):
        return None
    files = {file.get("name"): file for file in entry.get("assets") or [] if isinstance(file, dict)}
    name = installer_name(tag[1])
    installer, signature = files.get(name), files.get(name + SUFFIX)
    if installer is None or signature is None:
        return None
    sha256, size = _SHA256.fullmatch(str(installer.get("digest"))), installer.get("size")
    try:
        day = date.fromisoformat(str(entry.get("published_at"))[:10])
    except ValueError:
        return None
    if sha256 is None or type(size) is not int or size <= 0:
        return None
    return Release(tag[1], day, str(entry.get("body") or ""), size, sha256[1])


def whats_new(notes: str, chinese: bool) -> str:
    """The notes' part on what is new, as plain text; "" when they have none."""
    lines, heading = notes.replace("\r\n", "\n").split("\n"), re.compile(r"(#+)\s+(.*?)\s*$")
    wanted, inside, kept = (_CHINESE_NEW if chinese else _WHATS_NEW), not chinese, []
    level = 0  # of the wanted heading, once it has come
    for line in lines:
        if found := heading.match(line):
            if level and len(found[1]) <= level:
                break
            if found[2] == _CHINESE:
                inside = chinese
            elif inside and not level and found[2].replace("’", "'") == wanted:
                level = len(found[1])
                continue
        if level:
            kept.append(_plain(line))
    return "\n".join(kept).strip()


def _plain(line: str) -> str:
    line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)  # a picture is left out
    line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
    line = re.sub(r"^(\s*)[-*]\s+", r"\1• ", re.sub(r"^#+\s+", "", line))
    return line.replace("**", "").replace("`", "")
