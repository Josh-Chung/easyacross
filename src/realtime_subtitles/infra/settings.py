"""The Settings Contract's defaults, as the app reads them (config/defaults.toml).

From the source tree the file is read in place; the packaged app carries a
copy in its bundle (packaging/realtime_subtitles.spec). Each user's own
choices live in %APPDATA%\\RealtimeSubtitles\\settings.json: only what the user
changed, layered over the defaults, as plain JSON. Keys never go there
(TR9), and nothing from speech does (B1).

The file says which version of it this is. One without a version is from
before the languages could be chosen (issue #2): its user goes on with
Chinese and English, whatever language Windows speaks, so an update changes
nothing for them. A new user has no file, and starts from Windows' language.
One before version 3 is from before the tool was called EasyAcross: with no
save folder chosen, its user goes on saving in the folder of that time.
"""

import copy
import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Callable

from realtime_subtitles.infra.paths import settings_root

USER_FILE = "settings.json"
VERSION = 3  # the user file's: 2 since the [languages] section, 3 since the name EasyAcross
_BEFORE_LANGUAGES = {"translate_into": "zh-Hans", "second": "en", "pc_audio": "en_zh", "microphone": "en_zh"}
_BEFORE_EASYACROSS = {"path": r"{Documents}\Realtime Subtitles"}


def _defaults_path() -> Path:
    bundle = getattr(sys, "_MEIPASS", None)  # set only inside the packaged app
    root = Path(bundle) if bundle else Path(__file__).resolve().parents[3]
    return root / "config" / "defaults.toml"


def load_defaults() -> dict:
    """Every default setting, as nested tables."""
    return tomllib.loads(_defaults_path().read_text(encoding="utf-8"))


def user_settings_path() -> Path:
    """Where the user's own choices live: %APPDATA%\\RealtimeSubtitles\\settings.json."""
    return settings_root() / USER_FILE


def _user_choices(path: Path) -> dict:
    try:
        choices = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):  # damaged or unreadable: the defaults stand, and the next save replaces it
        return {}
    if not isinstance(choices, dict):
        return {}
    choices = {section: values for section, values in choices.items() if isinstance(values, dict)}
    stamp = choices.get("settings_file", {})
    if "version" not in stamp:
        choices["languages"] = {**_BEFORE_LANGUAGES, **choices.get("languages", {})}
    if not isinstance(stamp.get("version"), int) or stamp["version"] < 3:
        choices["save_folder"] = {**_BEFORE_EASYACROSS, **choices.get("save_folder", {})}
    return choices


def load_settings(path: Path | None = None) -> dict:
    """The defaults with the user's own choices on top."""
    settings = copy.deepcopy(load_defaults())
    for section, values in _user_choices(path or user_settings_path()).items():
        settings.setdefault(section, {}).update(values)
    return settings


def save_setting(section: str, key: str, value, path: Path | None = None) -> None:
    """Keep one choice. The file holds only what the user changed, and is replaced whole, never half-written."""
    path = path or user_settings_path()
    choices = _user_choices(path)
    choices.setdefault(section, {})[key] = value
    _write(choices, path)


def save_choices(values: dict[tuple[str, str], object], path: Path | None = None) -> None:
    """Keep several choices in one write (issue #10). One that is the default is no choice, and is dropped."""
    path, defaults = path or user_settings_path(), load_defaults()
    choices = _user_choices(path)
    for (section, key), value in values.items():
        if value == defaults.get(section, {}).get(key):
            choices.get(section, {}).pop(key, None)
        else:
            choices.setdefault(section, {})[key] = value
    _write({section: values for section, values in choices.items() if values}, path)


def forget_choices(gone: Callable[[str, str], bool], path: Path | None = None) -> None:
    """Drop the choices gone(section, key) names, in one write: their defaults hold again, a later version's too.
    The file keeps its version; without one it would count as an old one, with the languages of that time."""
    path = path or user_settings_path()
    choices = {section: {key: value for key, value in values.items() if not gone(section, key)}
               for section, values in _user_choices(path).items()}
    _write({section: values for section, values in choices.items() if values}, path)


def _write(choices: dict, path: Path) -> None:
    choices["settings_file"] = {"version": VERSION}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(choices, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
