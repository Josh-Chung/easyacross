"""What the [languages] settings choose, with Windows' display language for what the user has not chosen (issue #2, PRD F2)."""

from realtime_subtitles.infra.display_language import windows_display_language
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH
from realtime_subtitles.translation.direction import Targets
from realtime_subtitles.translation.languages import ENGLISH, from_windows, languages, same_language

OFF = "off"  # no second language


def targets_from(chosen: dict, windows: str) -> Targets:
    """Your language and the second one. A code the app does not know counts as not chosen."""
    yours = chosen["translate_into"] if chosen["translate_into"] in languages() else from_windows(windows)
    second = chosen["second"] if chosen["second"] in languages() or chosen["second"] == OFF else ENGLISH
    return Targets(yours, "" if second == OFF or same_language(second, yours) else second)


def spoken_from(chosen: dict, source: str, windows: str) -> str:
    """What a source speaks: EN_ZH, DETECT, or one language's code."""
    if chosen[source] in (EN_ZH, DETECT, *models.spoken_languages()):
        return chosen[source]
    return EN_ZH if windows.lower().split("-")[0] in ("en", "zh", "") else DETECT  # "": Windows cannot say


def targets_now(settings: dict) -> Targets:
    return targets_from(settings["languages"], windows_display_language())


def spoken_now(settings: dict, source: str) -> str:
    return spoken_from(settings["languages"], source, windows_display_language())
