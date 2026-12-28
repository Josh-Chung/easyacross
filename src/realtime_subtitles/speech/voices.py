"""Windows' own voices (docs/read-aloud.md, F1): which one reads a language, and the sound it makes, in memory.

Through SpeechSynthesizer and Python's WinRT bindings (MIT). It uses only
voices installed on this PC (Microsoft's SpeechSynthesizer page, read
2026-12-29), so no text leaves it (B1). The bindings take about 0.2 s to load,
so they load with the first use, on the reader's thread, never at the app's
start. Calls run on the caller's thread, in a COM apartment.
"""

import io
import wave
from dataclasses import dataclass

from realtime_subtitles.translation.languages import same_language

SLOW_RATE = 0.7  # of the voice's normal speed: a 3.4 s sentence lasts 4.7 s (measured 2026-12-29)
SPEAK_SECONDS = 10.0  # the longest wait for one piece's sound; the slowest measured took 0.35 s
CANTONESE = "yue"
CANTONESE_REGIONS = ("HK", "MO")  # Windows names its Cantonese voices as Chinese of Hong Kong
REGIONS = {"zh-Hans": "CN", "zh-Hant": "TW", "lzh": "CN"}  # Microsoft Translator's codes that name a writing


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    language: str  # a Windows tag, such as en-US

    @property
    def region(self) -> str:
        return self.language.split("-")[-1].upper() if "-" in self.language else ""


@dataclass(frozen=True)
class Sound:
    samples: bytes  # PCM
    rate: int
    channels: int
    bits: int

    @property
    def seconds(self) -> float:
        return len(self.samples) / (self.rate * self.channels * self.bits // 8)


def voice_for(language: str, installed: list[Voice], default: str) -> Voice | None:
    """The voice that reads language, one of the translator's codes: one of the region it names, else Windows'
    default voice if it speaks the language, else the first that does; None if none does."""
    if language == CANTONESE:
        fitting = [voice for voice in installed if voice.region in CANTONESE_REGIONS]
    else:
        spoken = "zh" if language in REGIONS else language
        fitting = [voice for voice in installed
                   if same_language(spoken, voice.language) and voice.region not in CANTONESE_REGIONS]
    region = REGIONS.get(language) or (language.split("-")[-1].upper() if "-" in language else "")
    best = [voice for voice in fitting if voice.region == region] + [voice for voice in fitting if voice.id == default]
    return next(iter(best + fitting), None)


class WindowsVoices:
    """The voices installed now, and their sound."""

    def installed(self) -> tuple[list[Voice], str]:
        """(every voice, the id of the one Windows uses by default), read afresh."""
        from winrt.windows.media.speechsynthesis import SpeechSynthesizer

        found = [Voice(voice.id, voice.display_name, voice.language) for voice in SpeechSynthesizer.all_voices]
        return found, SpeechSynthesizer.default_voice.id if found else ""

    def speak(self, text: str, voice: Voice, slowly: bool) -> Sound:
        """text as sound; nothing is played or written."""
        from winrt.windows.foundation import AsyncStatus
        from winrt.windows.media.speechsynthesis import SpeechSynthesizer
        from winrt.windows.storage.streams import DataReader

        def done(operation):
            if operation.wait(SPEAK_SECONDS) != AsyncStatus.COMPLETED:
                raise OSError("Windows' voice gave no sound")
            return operation.get_results()

        with SpeechSynthesizer() as synthesizer:
            synthesizer.voice = next(one for one in SpeechSynthesizer.all_voices if one.id == voice.id)
            synthesizer.options.speaking_rate = SLOW_RATE if slowly else 1.0
            with done(synthesizer.synthesize_text_to_stream_async(text)) as stream:
                data = bytearray(stream.size)
                with DataReader(stream.get_input_stream_at(0)) as reader:
                    done(reader.load_async(len(data)))
                    reader.read_bytes(data)
        with wave.open(io.BytesIO(bytes(data))) as sound:
            return Sound(sound.readframes(sound.getnframes()), sound.getframerate(), sound.getnchannels(),
                         8 * sound.getsampwidth())
