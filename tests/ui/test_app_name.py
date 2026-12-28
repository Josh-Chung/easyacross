"""The tool's name as the user sees it, the same in all three languages (docs/rename-easyacross.md F1)."""

import tomllib
from pathlib import Path

from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.ui.tray import APP_NAME

WORDING = Path(__file__).resolve().parents[2] / "src" / "realtime_subtitles" / "wording"
OLD_NAMES = ("Realtime Subtitles", "RealtimeSubtitles")


def _texts(value) -> list[str]:
    if isinstance(value, dict):
        return [text for key, inner in value.items() for text in (key, *_texts(inner))]
    return [value] if isinstance(value, str) else []


def test_the_app_is_called_easyacross():
    assert APP_NAME == "EasyAcross"


def test_no_text_in_any_language_has_the_old_name():
    catalogs = sorted(WORDING.rglob("*.toml"))
    assert {path.parent.name for path in catalogs} >= {"zh_Hans", "zh_Hant"}
    shown = [(path.name, text) for path in catalogs for text in _texts(tomllib.loads(path.read_text(encoding="utf-8")))]
    assert len(shown) > 200  # the catalogs were read
    assert [found for found in shown if any(name in found[1] for name in OLD_NAMES)] == []


def test_a_new_user_s_files_go_to_a_folder_with_the_new_name():
    assert load_defaults()["save_folder"]["path"] == r"{Documents}\EasyAcross"
