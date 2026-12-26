"""The user's presets (issue #10, docs/presets.md F2): a name and the 15 settings that change with what is watched.

A setting is a (section, key) pair, as in config/defaults.toml. The list
below is all a preset can hold: a translator or a saving switch written into
the file by hand is not read (B2, B1). A value this version does not know is
skipped, and the rest of its preset still works.

Back to previous settings: when a preset is picked, the settings of that
moment are remembered if no preset holds them, in memory only. What an
earlier pick left behind is not the user's own, so it never takes their
place: looking around keeps the way back.
"""

from pathlib import Path
from typing import Callable, Iterable, NamedTuple

from realtime_subtitles.app.reset import Name
from realtime_subtitles.infra.presets_file import keep_aside, read_entries, write_entries
from realtime_subtitles.infra.wording import t
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO
from realtime_subtitles.translation.choices import OFF
from realtime_subtitles.translation.languages import languages
from realtime_subtitles.ui import theme, tokens

NAME_LENGTH = 30
MOST = 20  # presets: more would not fit a menu
_LOOK = {"font_family": "font_family", "font_size": "size_original", "background_opacity": "background_opacity",
         "original_color": "original", "translation_color": "translation"}  # None: the theme's own


def _is_switch(value) -> bool:
    return isinstance(value, bool)


def _is_spoken(value) -> bool:
    return isinstance(value, str) and value in ("automatic", EN_ZH, DETECT, *models.spoken_languages())


def _is_language(*others: str) -> Callable[[object], bool]:
    return lambda value: isinstance(value, str) and (value in others or value in languages())


def _is_number(limits: tuple, kinds: tuple, optional: bool = True) -> Callable[[object], bool]:
    return lambda value: (optional and value is None) or (
        isinstance(value, kinds) and not isinstance(value, bool) and limits[0] <= value <= limits[1])


def _is_color(value) -> bool:
    return value is None or theme.is_color(value)


# in the order they take effect: a source starts in its new language, never in the old one
SETTINGS: dict[Name, Callable[[object], bool]] = {
    ("languages", "translate_into"): _is_language("follow_windows"),
    ("languages", "second"): _is_language("automatic", OFF),
    ("languages", PC_AUDIO): _is_spoken,
    ("languages", MICROPHONE): _is_spoken,
    ("sources", PC_AUDIO): _is_switch,
    ("sources", MICROPHONE): _is_switch,
    ("lines", "one_sentence_per_line"): _is_switch,
    ("window", "theme"): lambda value: isinstance(value, str) and value in theme.THEMES,
    ("window", "font_family"): lambda value: value is None or isinstance(value, str) and bool(value.strip()),
    ("window", "font_size"): _is_number(tokens.FONT_SIZE_RANGE, (int,)),
    ("window", "original_color"): _is_color,
    ("window", "translation_color"): _is_color,
    ("window", "background_opacity"): _is_number(tokens.OPACITY_BACKGROUND_RANGE, (int, float)),
    ("window", "line_pairs"): _is_number(tokens.LINE_PAIRS_RANGE, (int,), optional=False),
    ("window", "show_source_mark"): _is_switch,
}

Values = dict[Name, object]


class Preset(NamedTuple):
    name: str
    values: Values


class Shown(NamedTuple):
    """What every list of presets shows."""

    presets: tuple[Preset, ...] = ()
    now: frozenset[str] = frozenset()  # the names of those that hold what the settings are now
    back: bool = False  # whether Back to previous settings would change something


def values_now(settings: dict) -> Values:
    return {(section, key): settings.get(section, {}).get(key) for section, key in SETTINGS}


def in_effect(values: Values) -> Values:
    """The same values, each "the theme's own" as what the theme gives."""
    look = theme.load_look(values.get(("window", "theme"), theme.DEFAULT_THEME), {key: values.get(("window", key)) for key in _LOOK})
    return {**values, **{("window", key): getattr(look, name) for key, name in _LOOK.items() if ("window", key) in values}}


def changes(settings: dict, values: Values) -> Values:
    """Those of the values that would change the settings: none, when the settings are already like that. In one
    theme, its own font or color and the same one chosen by hand are alike."""
    now, theme_name = values_now(settings), ("window", "theme")
    alike = in_effect(now)
    after = in_effect({**now, **values})
    same_theme = alike[theme_name] == after[theme_name]
    return {name: values[name] for name in SETTINGS if name in values and now[name] != values[name]
            and not (same_theme and alike[name] == after[name])}


def name_problem(name: str, names: Iterable[str], renamed: str = "") -> str:
    """Why a name cannot be used, in words; empty when it can. renamed: the preset that gets it, if it is not new."""
    names = list(names)
    if not 1 <= len(name.strip()) <= NAME_LENGTH:
        return t("A name needs 1 to {most} characters.", most=NAME_LENGTH)
    if any(name.strip().casefold() == other.casefold() for other in names if other != renamed):
        return t("There is already a preset with this name.")
    if not renamed and len(names) >= MOST:
        return t("There can be {most} presets at most. Delete one first.", most=MOST)
    return ""


class Presets:
    """The user's presets, as the file has them. A change is written first: if that raises, nothing has changed."""

    def __init__(self, path: Path):
        self._path = path
        self._before: Values | None = None  # for Back to previous settings
        self._last: tuple[Values, Values] | None = None  # what the last pick asked for, and what it left at once
        entries = read_entries(path)
        read = [_from_entry(entry) for entry in entries or []]
        self.all: tuple[Preset, ...] = ()
        for preset, _ in read:
            if preset is not None and not any(preset.name.casefold() == other.name.casefold() for other in self.all):
                self.all += (preset,)
        self._whole = entries is not None and all(whole for _, whole in read) and len(self.all) == len(read)

    def shown(self, settings: dict) -> Shown:
        return Shown(self.all, frozenset(self._holding(settings)), bool(self.back(settings)))

    def _holding(self, settings: dict) -> list[str]:
        return [preset.name for preset in self.all if not changes(settings, preset.values)]

    def find(self, name: str) -> Preset | None:
        return next((preset for preset in self.all if preset.name == name), None)

    # --- the user's work on them --------------------------------------------------------

    def save(self, name: str, settings: dict) -> None:
        self._write((*self.all, Preset(name.strip(), values_now(settings))))

    def update(self, name: str, settings: dict) -> None:
        self._write(tuple(Preset(name, values_now(settings)) if preset.name == name else preset for preset in self.all))

    def rename(self, name: str, new: str) -> None:
        self._write(tuple(preset._replace(name=new.strip()) if preset.name == name else preset for preset in self.all))

    def delete(self, name: str) -> None:
        self._write(tuple(preset for preset in self.all if preset.name != name))
        self._last = None  # what it left is in no preset now

    def _write(self, presets: tuple[Preset, ...]) -> None:
        if not self._whole:
            keep_aside(self._path)
            self._whole = True
        write_entries([_to_entry(preset) for preset in presets], self._path)
        self.all = presets

    # --- back to previous settings --------------------------------------------------------

    def picked(self, values: Values, before: dict, after: dict) -> None:
        """A preset was picked: these values, the settings before it, and the settings it left at once."""
        if not self._holding(before) and not self._left_by_a_pick(values_now(before)):
            self._before = values_now(before)
        self._last = (values, values_now(after))

    def _left_by_a_pick(self, now: Values) -> bool:
        """Nothing was changed by hand since the last pick, whose languages may still wait for a speech model."""
        if self._last is None:
            return False
        asked, left = self._last
        return all(value in (asked.get(name, left[name]), left[name]) for name, value in now.items())

    def back(self, settings: dict) -> Values:
        """What Back to previous settings would change now."""
        return changes(settings, self._before) if self._before is not None else {}

    def went_back(self) -> None:
        self._last = None


def _from_entry(entry) -> tuple[Preset | None, bool]:
    """The preset an entry holds, if any, and whether all of the entry was understood."""
    name, sections = (entry.get("name"), entry.get("settings")) if isinstance(entry, dict) else (None, None)
    if not isinstance(name, str) or name_problem(name, ()) or name != name.strip() or not isinstance(sections, dict):
        return None, False
    given = {(section, key): value for section, keys in sections.items() if isinstance(keys, dict)
             for key, value in keys.items()}
    values = {setting: given[setting] for setting, known in SETTINGS.items() if setting in given and known(given[setting])}
    return (Preset(name, values) if values else None), len(values) == len(given)


def _to_entry(preset: Preset) -> dict:
    sections: dict[str, dict] = {}
    for (section, key), value in preset.values.items():
        sections.setdefault(section, {})[key] = value
    return {"name": preset.name, "settings": sections}
