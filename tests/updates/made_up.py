"""A made-up GitHub for the tests: releases with small installers, signed by a made-up key."""

import hashlib
import io
import json

from realtime_subtitles.updates.releases import DOWNLOADS, LIST
from realtime_subtitles.updates.signature import signed_text, written
from tests.updates.signing import MadeUpKey

KEY = MadeUpKey()
NOTES = """**Short line.**

**[中文说明](#中文说明)**

## What's new

- **Faster {v}.** Click **Start**, or see [the guide](https://example.com/a).
### A detail
More ![x](https://example.com/track.png)words

## Install or update

1. Download it.

## 中文说明

### 新变化

- **更快 {v}。** 点击 **开始**。

### 安装或更新

下载。
"""


def installer(version: str) -> bytes:
    return f"installer {version} ".encode() * 40


def entry(version: str, **changes) -> dict:
    data, name = installer(version), f"EasyAcross-Setup-{version}.exe"
    files = [{"name": name, "size": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest()},
             {"name": name + ".sig", "size": 89, "digest": None}]
    return {"tag_name": "v" + version, "draft": False, "prerelease": False, "published_at": "2027-01-12T10:00:00Z",
            "body": NOTES.replace("{v}", version), "assets": files, **changes}


TEST_SLICE = {"tag_name": "test-slice-1", "draft": False, "prerelease": False, "published_at": "2026-12-12T14:20:12Z",
              "body": "", "assets": [{"name": "ascend-slice.wav", "size": 5, "digest": "sha256:" + "0" * 64}]}


class GitHub:
    def __init__(self, *versions, key=KEY):
        self.entries, self.asked, self.key, self.broken = [entry(version) for version in versions] + [TEST_SLICE], [], key, {}

    def ask(self, url, most=0):
        self.asked.append(url)
        if url in self.broken:
            raise self.broken[url]
        if url == LIST:
            return json.dumps(self.entries).encode()
        version = url.removeprefix(DOWNLOADS).split("/")[0][1:]
        data = installer(version)
        return written(self.key.sign(signed_text(version, len(data), hashlib.sha256(data).hexdigest()))).encode()

    def open(self, url, offset=0):
        self.asked.append(url)
        if url in self.broken:
            raise self.broken[url]
        return io.BytesIO(installer(url.removeprefix(DOWNLOADS).split("/")[0][1:])[offset:]), offset
