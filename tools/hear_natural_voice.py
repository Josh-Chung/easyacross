"""Does the natural English voice leave a word out (docs/natural-voice.md, Checks)?

Each sentence of tests/fixtures/natural_voice_sentences.txt is read by the
real voice, in the parts a reading uses, and written down by the app's own
recognizer for English. Sentences where the two differ are printed, to be
looked at by hand: the recognizer makes mistakes too. Nothing is played.

    python tools/hear_natural_voice.py [which group of 20: 1, 2 or 3] [the voice's folder]
"""

import re
import sys
from pathlib import Path

import numpy as np

from realtime_subtitles.app.natural_voice import load_voice
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.sherpa_engine import load_whole_sentence
from realtime_subtitles.speech.english_numbers import written_out
from realtime_subtitles.speech.natural_voice import Saying

SENTENCES = Path(__file__).parents[1] / "tests" / "fixtures" / "natural_voice_sentences.txt"
GROUP = 20
AHEAD = 2.0  # seconds of sound waiting, as in the middle of a reading


def words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", written_out(text).lower().replace("'", "").replace("’", ""))


def say(voice, sentence: str) -> tuple[np.ndarray, int] | None:
    sounds = voice.sounds(sentence, False)
    if sounds is None:
        return None
    made, ahead, saying = [], 0.0, Saying(sounds)
    while saying.rest:
        made.append(voice.speak(saying, ahead)[0])
        ahead = AHEAD
    return np.concatenate([np.frombuffer(one.samples, "<i2") for one in made]).astype(np.float32) / 32768, made[0].rate


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2:
        folder, kept = Path(sys.argv[2]), models.model_dir
        models.model_dir = lambda spec: folder if spec.kind == "voice" else kept(spec)
    lines = SENTENCES.read_text(encoding="utf-8").splitlines()
    if len(sys.argv) > 1:
        lines = lines[(int(sys.argv[1]) - 1) * GROUP:int(sys.argv[1]) * GROUP]
    voice = load_voice()
    spec, _ = models.for_spoken("fr")  # the whole-sentence model that also hears English best
    hears, same = load_whole_sentence(spec, models.model_dir(spec)), 0
    for line in lines:
        if (said := say(voice, line)) is None:
            print(f"for Windows' voice: {line}", flush=True)
            continue
        sound, rate = said
        stream = hears.create_stream()
        stream.accept_waveform(rate, np.concatenate([np.zeros(rate // 2, np.float32), sound, np.zeros(rate // 2, np.float32)]))
        hears.decode_stream(stream)
        if words(line) == words(stream.result.text):
            same += 1
        else:
            print(f"read:  {line}\nheard: {stream.result.text}", flush=True)
    print(f"{same} of {len(lines)} the same, word for word")


if __name__ == "__main__":
    main()
