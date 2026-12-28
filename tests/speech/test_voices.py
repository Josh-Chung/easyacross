"""F1 (docs/read-aloud.md): Windows' voices, which one reads a language, and the sound it makes."""

import array

import pytest

from realtime_subtitles.audio.core_audio import run_on_com_thread
from realtime_subtitles.speech.voices import Voice, WindowsVoices, voice_for

ZIRA, DAVID = Voice("zira", "Zira", "en-US"), Voice("david", "David", "en-US")
GEORGE = Voice("george", "George", "en-GB")
HUIHUI, HANHAN, TRACY = Voice("huihui", "Huihui", "zh-CN"), Voice("hanhan", "Hanhan", "zh-TW"), Voice("tracy", "Tracy", "zh-HK")
PARIS, QUEBEC = Voice("paris", "Hortense", "fr-FR"), Voice("quebec", "Caroline", "fr-CA")


@pytest.mark.parametrize(("language", "installed", "default", "chosen"), [
    ("en", [DAVID, ZIRA, GEORGE], "zira", ZIRA),  # Windows' own choice, if it speaks the language
    ("en", [HUIHUI, DAVID, ZIRA], "huihui", DAVID),
    ("fr-ca", [PARIS, QUEBEC], "paris", QUEBEC),  # the region the language names comes first
    ("fr", [PARIS, QUEBEC], "quebec", QUEBEC),
    ("fr-ca", [PARIS], "", PARIS),
    ("ja", [ZIRA, HUIHUI], "zira", None),
    ("zh-Hans", [HANHAN, HUIHUI], "hanhan", HUIHUI), ("zh-Hant", [HUIHUI, HANHAN], "huihui", HANHAN),
    ("zh-Hant", [HUIHUI], "huihui", HUIHUI), ("zh-Hans", [HANHAN], "", HANHAN),
    ("zh-Hant", [TRACY], "tracy", None),  # Cantonese is no Mandarin
    ("yue", [HUIHUI, HANHAN, TRACY], "huihui", TRACY), ("yue", [HUIHUI, HANHAN], "huihui", None),
    ("lzh", [HUIHUI], "huihui", HUIHUI),
    ("", [ZIRA], "zira", None),
])
def test_which_voice_reads_a_language(language, installed, default, chosen):
    assert voice_for(language, installed, default) == chosen


def test_windows_voices_make_sound_in_memory_and_slowly_it_lasts_longer():
    """Windows' own voices, on this PC; nothing is played."""
    voices, text = WindowsVoices(), "one, two, three & <four>"
    installed, default = run_on_com_thread(voices.installed)
    if not installed:
        pytest.skip("Windows has no voice here")
    assert default in [voice.id for voice in installed]
    normal, slow = (run_on_com_thread(voices.speak, text, installed[0], slowly) for slowly in (False, True))
    samples = array.array("h", normal.samples)
    assert normal.bits == 16 and max(samples) > 1000  # speech, not silence
    assert normal.seconds == pytest.approx(len(samples) / normal.rate / normal.channels)
    assert slow.seconds > 1.2 * normal.seconds
