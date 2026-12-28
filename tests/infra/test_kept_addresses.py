"""The addresses that keep the tool's old name, so an update loses nothing (docs/rename-easyacross.md F5).

Each value is what versions 0.1.0 and 0.2.0 used. Changing one would start the
app as if new for everyone who has it: no settings, no keys, the models to
download again, or a second app beside the first.
"""

import re
from pathlib import Path

from realtime_subtitles.infra import paths
from realtime_subtitles.translation import keys

ROOT = Path(__file__).resolve().parents[2]


def test_the_settings_and_the_data_stay_in_the_folders_an_earlier_version_made(monkeypatch, tmp_path):
    monkeypatch.delenv("RTS_DATA_DIR", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    assert paths.settings_root() == tmp_path / "roaming" / "RealtimeSubtitles"
    assert paths.data_root() == tmp_path / "local" / "RealtimeSubtitles"
    assert paths.DATA_DIR_VARIABLE == "RTS_DATA_DIR"


def test_the_keys_stay_under_the_names_an_earlier_version_gave_them():
    assert keys._entry("microsoft") == ("RealtimeSubtitles:microsoft", "microsoft")


def test_the_installer_goes_on_finding_the_earlier_version():
    script = (ROOT / "packaging" / "realtime_subtitles.iss").read_text(encoding="utf-8")
    assert re.findall(r"^AppId=(.*)$", script, re.MULTILINE) == ["RealtimeSubtitles-c22f767b-eb27-43df-ae92-05e4c2becd3b"]
    assert "UsePreviousAppDir" not in script  # yes by default: an update stays in the folder it is in
