"""--test-my-pc: Test my PC from the command line, and the program its window runs (audio-and-recognition.md RE6).

It checks that the speech model is in place, fetches the public test slice
if it is missing (pinned and retried like the model, RE5), then measures with
the app's own engines (pctest/test_my_pc.py), printing a progress line every
10 seconds, and prints the report. Every line is flushed as it is printed,
so the window can follow a run as it goes. The numbers -- never any text the
recognizer heard -- are saved in the data folder's pc-test/; --report also
writes them, with the advice and the report's lines, to a file the window
reads. For the window, progress comes as fields, one JSON object a line, and
its words in the window's language (--language), so it never reads meaning
out of words.

--my-languages measures the speech models of the languages chosen for the two
sources, on or not, as the app would hear them (issue #2, PRD F12).
"""

import json
import os
import platform
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from realtime_subtitles.app import model_download
from realtime_subtitles.app import two_models
from realtime_subtitles.app.model_download import DownloadPlan, disk_free, megabytes
from realtime_subtitles.infra import pinned, wording
from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.infra.settings import load_settings
from realtime_subtitles.infra.wording import t
from realtime_subtitles.pctest import test_my_pc as check
from realtime_subtitles.pctest.runner import TestItem, stream_seconds
from realtime_subtitles.pctest.test_set import SLICE_WAV, load_slice, read_wav_16k, slice_dir, slice_files, slice_reference
from realtime_subtitles.recognition import models
from realtime_subtitles.recognition.engine import DETECT, EN_ZH, MICROPHONE, PC_AUDIO, Engine
from realtime_subtitles.recognition.sherpa_engine import EngineMaker
from realtime_subtitles.translation.choices import spoken_now
from realtime_subtitles.translation.languages import languages

TICK_SECONDS = 10


def cpu_name() -> str:
    """The processor's name as Windows gives it."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return " ".join(str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).split())
    except OSError:
        return platform.processor() or "an unknown processor"


def app_engines(key: str, line_closing_silence: float) -> Callable[[check.Setup], dict[str, Engine]]:
    """The engines as the app makes them: the model loaded once with the threads asked and the app's
    line-closing silence (Settings Contract row 19), a decoder per source."""

    def engines_for(setup: check.Setup) -> dict[str, Engine]:
        maker = EngineMaker(key, setup.threads, line_closing_silence)
        return {source: maker(source) for source in setup.sources}

    return engines_for


class MyLanguages:
    """What the user chose for the two sources, and the models that hear it."""

    def __init__(self, settings: dict):
        self._settings = settings
        self.spoken = {source: spoken_now(settings, source) for source in check.BOTH}
        heavy = models.heavy_mix(self.spoken.values())
        self.lighter = heavy and two_models.wants_lighter(settings)
        self.can_lighten = heavy and not self.lighter and not self._problems(True)

    def _problems(self, lighter: bool) -> list[str]:
        specs = {spec.key: spec for spoken in self.spoken.values()
                 for spec in models.with_helpers(models.for_spoken(spoken, lighter)[0])}
        return [found for spec in specs.values() for found in models.check_files(spec, models.model_dir(spec))]

    def problems(self) -> list[str]:
        return self._problems(self.lighter)

    def engines_for(self, setup: check.Setup) -> dict[str, Engine]:
        """As the app makes them (app/speech_models.py): a model once, or once a language where it is told that as
        it loads."""
        makers, engines = {}, {}
        for source in setup.sources:
            spec, language = models.for_spoken(self.spoken[source], setup.lighter)
            copy = (spec.key, language if spec.told_at_load else "")
            if copy not in makers:
                makers[copy] = EngineMaker(spec.key, setup.threads, self._settings["recognition"]["line_closing_silence"],
                                           copy[1])
            engines[source] = makers[copy](source, language)
        return engines

    def models_text(self) -> str:
        """Each source's language and the model that hears it."""
        heard = {source: (_name(spoken), models.for_spoken(spoken, self.lighter)[0].name)
                 for source, spoken in self.spoken.items()}
        (pc, pc_model), (mic, mic_model) = heard[PC_AUDIO], heard[MICROPHONE]
        return t("PC audio, {pc}: {pc_model}; microphone, {mic}: {mic_model}", pc=pc, pc_model=pc_model, mic=mic,
                 mic_model=mic_model)


def _name(spoken: str) -> str:
    fixed = {EN_ZH: t("English and Chinese"), DETECT: t("Detect automatically")}
    return fixed.get(spoken) or languages()[spoken].name(wording.language())


def fetch_slice(say, opener=pinned.open_url, free=disk_free, pause=time.sleep) -> list[str]:
    """Fetch whatever of the slice is missing or wrong; the problems left, empty when every file matches its pin."""
    folder, files = slice_dir(), slice_files()
    wrong = pinned.failing(files, folder)
    if not wrong:
        return []
    needed = sum(file.size for file in wrong)
    manifest = load_slice()
    plan = DownloadPlan(manifest["name"], manifest["release"], folder, tuple(wrong), needed, free(folder))
    if not plan.room:
        return [t("Not enough free space for the public test slice in {folder}: it needs {needed}, and {free} is free.",
                  folder=folder, needed=megabytes(plan.bytes_left), free=megabytes(plan.free_bytes))]
    say(t("Downloading the public test slice ({size}) ...", size=megabytes(needed)))
    return model_download.run(plan, opener, pause=pause)


def command(out=sys.stdout, minutes: float = check.MINUTES, report: Path | None = None, mine: bool = False, *, opener=pinned.open_url,
            free=disk_free, pause=time.sleep, measure_one=None, tick_seconds: float = TICK_SECONDS) -> int:
    """Test my PC; 0 once the report is printed -- a PC too slow is a result, not a failure."""
    lock = threading.Lock()

    def say(line: str) -> None:
        with lock:
            out.write(line + "\n")
            out.flush()

    spec = models.load_model_spec()
    own = MyLanguages(load_settings()) if mine else None
    if own.problems() if own else models.check_files(spec, models.model_dir(spec)):
        say(t("The speech model is not downloaded yet. Download it first -- the app offers it at Start, and a "
              "console runs --download-model -- then run Test my PC again."))  # in a console and in the window alike
        return 1
    if problems := fetch_slice(say, opener, free, pause):
        say(t("The public test slice could not be downloaded: {problems}", problems="; ".join(problems)))
        say(t("Run Test my PC again: the download continues where it stopped."))
        return 1
    seconds = played = minutes * 60
    if measure_one is None:
        folder = slice_dir()
        item = TestItem("ascend", read_wav_16k(folder / SLICE_WAV), slice_reference(folder))
        played = stream_seconds([item], seconds)  # never less than one whole pass of the slice, so it is all scored
        engines_for = own.engines_for if own else app_engines(spec.key, load_settings()["recognition"]["line_closing_silence"])

        def measure_one(setup: check.Setup) -> check.Measurement:
            return check.measure(setup, engines_for, item, seconds, scored=own is None,
                                 short_of_memory=two_models.short_of_memory)

    def timed(setup: check.Setup) -> check.Measurement:
        stop, started = threading.Event(), time.monotonic()

        def tick() -> None:
            while not stop.wait(tick_seconds):
                elapsed = time.monotonic() - started
                say(check.tick_line(elapsed, played) if report is None else
                    check.progress_line(check.tick_event(elapsed, played)))

        ticker = threading.Thread(target=tick, daemon=True)
        ticker.start()
        try:
            return measure_one(setup)
        finally:
            stop.set()
            ticker.join()

    def tell(event: tuple) -> None:
        if event[0] == "started":
            say(check.run_line(event[1], event[2], played, event[3]) if report is None else
                check.progress_line(check.run_event(event[1], event[2], event[3])))

    done = check.run(timed, tell, *((own.lighter, own.can_lighten) if own else ()))
    advice = check.recommend(done, mine)
    model = own.models_text() if own else spec.name
    cpu, processors = cpu_name(), os.cpu_count() or 1
    text = check.report_text(done, advice, model, cpu, processors, played)
    record = check.result_record(done, advice, spec.key, cpu, processors, played)
    if own:
        record["model"] = {source: models.for_spoken(spoken, own.lighter)[0].key for source, spoken in own.spoken.items()}
        record["languages"] = own.spoken
    saved = data_root() / "pc-test" / f"test-my-pc-{time.strftime('%Y-%m-%d_%H-%M-%S')}.json"
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps(record, indent=1), encoding="utf-8")
    say("")
    for line in text.splitlines():
        say(line)
    say(t("Saved: {path}", path=saved))
    if report is not None:
        details = check.report_details(done, model, cpu, processors, played)
        report.write_text(json.dumps({**record, "advice": advice.text, "details": details}, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    return 0
