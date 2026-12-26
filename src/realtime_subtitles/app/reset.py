"""What a reset to the defaults changes (issue #9, docs/reset-settings.md): plain facts for the Settings window's
question and for the controller, which applies them.

A setting is a (section, key) pair, as in config/defaults.toml. One that is
kept whatever is reset: the speech models' folder, whose default could mean
downloading them all again.
"""

import copy
from typing import Iterable

from realtime_subtitles.infra.settings import load_defaults
from realtime_subtitles.ui import theme

Name = tuple[str, str]
KEPT: frozenset[Name] = frozenset({("speech_models", "folder")})
PLACES = "window_positions"  # the section with the subtitle window's place on each monitor setup; no defaults
# the user's own look on top of the theme: no default is written down, the theme gives it
_OWN_LOOK = {"font_family": "font_family", "font_size": "size_original", "background_opacity": "background_opacity",
             "original_color": "original", "translation_color": "translation"}
# a running session keeps what it opened with; the rest applies at once, or has its own word (Restart now)
NEXT_SESSION: frozenset[Name] = frozenset({
    ("microphone", "device"), ("microphone", "input_channel"), ("echo_guard", "mute_microphone_while_pc_plays"),
    ("cleanup", "repeats_and_fillers"), ("recognition", "threads"), ("translator", "provider"),
    ("translator", "models"), ("translator", "base_url"), ("translator", "region")})
_FIRST = ("languages", "speech_models", "sources")  # a source starts in its new language, never in the old one


def every_setting() -> list[Name]:
    """All that has a default, the kept ones left out, in the order they take effect."""
    names = [(section, key) for section, values in load_defaults().items() for key in values]
    names += [("window", key) for key in _OWN_LOOK]
    ranks = {section: rank for rank, section in enumerate(_FIRST)}
    return sorted((name for name in names if name not in KEPT), key=lambda name: ranks.get(name[0], len(_FIRST)))


def changes(settings: dict, names: Iterable[Name] | None = None) -> dict[Name, object]:
    """Each of the named settings -- every one, with none named -- that is not at its default, and that default."""
    defaults, wanted = load_defaults(), None if names is None else set(names)
    plain = theme.load_look(defaults["window"]["theme"], {})
    changed = {}
    for section, key in every_setting():
        if wanted is not None and (section, key) not in wanted:
            continue
        now, default = settings.get(section, {}).get(key), defaults.get(section, {}).get(key)
        if section == "window" and key in _OWN_LOOK:
            same = now is None or now == getattr(plain, _OWN_LOOK[key])
        else:
            same = now == default
        if not same:
            changed[section, key] = default
    return changed


def after(settings: dict, changed: dict[Name, object]) -> dict:
    """The settings with those changes made."""
    result = copy.deepcopy(settings)
    for (section, key), value in changed.items():
        result.setdefault(section, {})[key] = value
    return result
