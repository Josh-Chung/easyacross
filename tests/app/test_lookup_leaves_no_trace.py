"""A lookup's trace (B1, TR9; #7's Step 5): it reaches the translator alone, and no file but the lookups file.

A child process runs the real lookup flow -- the real Microsoft connector
pointed at a local stub, the real log file, a settings save, the usage count
and the real lookups file -- with %APPDATA%, %LOCALAPPDATA% and %TEMP%
pointed at fresh folders. Only the selection is given, as UI Automation
would read it: a known phrase and a test card number, which the user hides.
Its text and its
translation are then read aloud by Windows' voices, into a player that keeps
quiet (docs/read-aloud.md); its English part also by the natural voice, where
that is on this PC (docs/natural-voice.md). Every connection the child opens and every name it looks up is recorded:
the network scan. Then every file under those folders is searched, as
UTF-8 and as UTF-16, for the phrase, the card number and the key: with Save
lookups off; with it on, where only the lookups file may hold the phrase,
the card still hidden; and after the process is killed once the lookup is
done. A lookup from the screen (docs/screen-lookup.md) is run the same way: the
same text, drawn as a picture and read by the real models, whose picture and
its pieces may be in no file either. Its star is then clicked in the real
popup, and Lookups... opened and searched (docs/lookup-study.md): with saving
off the question is answered Cancel and nothing may be kept; with it on, the
card's file is the second one that may hold the phrase. The child prints only its progress and the places it reached, never
the text.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from realtime_subtitles.recognition import models
from tests.translation.conftest import StubServer

PHRASES = ("zebra quartz lighthouse", "斑马石英灯塔")
CARD = "4111 1111 1111 1111"  # the test card number: it looks private, so the user is asked and hides it
HIDDEN = (CARD, CARD.replace(" ", ""))
KEY = "scan-key-7f3a9c41d2e8"  # a known key, searched for afterwards (TR9)
TEXT = f"{PHRASES[0]} {PHRASES[1]} {CARD}"

CHILD = r"""
import json, os, queue, socket, sys, time
from pathlib import Path

stub_url, mode, save, key, text = sys.argv[1], sys.argv[2], Path(sys.argv[3]), sys.argv[4], sys.argv[5]
screen_files = sys.argv[6:]  # the finder, the reader and its characters: the text is read from a picture

reached = set()  # the network scan: every connection opened and every name looked up, from here on
real_connect, real_getaddrinfo = socket.socket.connect, socket.getaddrinfo


def connect(self, address):
    reached.add(f"{address[0]}:{address[1]}")
    return real_connect(self, address)


def getaddrinfo(host, *args, **kwargs):
    reached.add(f"name {host}")
    return real_getaddrinfo(host, *args, **kwargs)


socket.socket.connect, socket.getaddrinfo = connect, getaddrinfo

from realtime_subtitles.app import lookups as flow
from realtime_subtitles.app.lookup_study import LookupStudy
from realtime_subtitles.app.screen_text import ScreenText
from realtime_subtitles.app.translate import usage_file
from realtime_subtitles.infra.log import start_log_file
from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.infra.settings import load_defaults, save_setting, user_settings_path
from realtime_subtitles.lookup import selection
from realtime_subtitles.lookup.history import LookupHistory
from realtime_subtitles.lookup.screen_reader import ScreenReader
from realtime_subtitles.output.lookups_file import LookupsFile
from realtime_subtitles.pipeline.own_voice import OwnVoice
from realtime_subtitles.speech.reader import Reader
from realtime_subtitles.translation.microsoft import MicrosoftTranslator
from realtime_subtitles.translation.quota import Usage

start_log_file(data_root() / "logs")
settings = load_defaults()
settings["lookups"]["save"] = mode != "off"
settings["save_folder"]["path"] = str(save)
settings["languages"]["translate_into"] = "zh-Hans"  # whatever this PC's Windows speaks
save_setting("lookups", "save", mode != "off")  # a settings file, to be searched too
history = LookupHistory()
study = LookupStudy(settings, history, save / "default", user_settings_path().parent, run=lambda work: work())
shown = queue.Queue()
lookups = flow.Lookups(settings, shown.put, Usage(usage_file()),
                       read=lambda: selection.Reading(selection.READ, text, program="notepad.exe"),
                       provider_for=lambda translator: (MicrosoftTranslator(key, endpoint=stub_url), ""),
                       key_of=lambda provider: key, warm_for=10.0, warm_gap=0.2,
                       read_picture=ScreenText(lambda: ScreenReader(*map(Path, screen_files))).read,
                       save_lookup=LookupsFile(save / "default", notify=shown.put).add)


def wait_for(kind):
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        try:
            state = shown.get(timeout=0.1)
        except queue.Empty:
            continue
        if getattr(state, "kind", None) == kind:
            return state
    print(f"no {kind}", flush=True)
    sys.exit(1)


from PySide6.QtWidgets import QApplication

qt = QApplication([])
if screen_files:
    from tests.lookup.screen_samples import LIGHT, drawn

    picture = drawn(text, "Microsoft YaHei", 24, 900, LIGHT)
    lookups.look_up_picture(picture)
else:
    lookups.look_up()
asked = wait_for(flow.PRIVATE)
lookups.choose(asked.number, flow.HIDE)  # Hide them and send the rest
done = wait_for(flow.TRANSLATED)

from realtime_subtitles.ui.lookup_history import LookupHistoryWindow
from realtime_subtitles.ui.lookup_popup import NO_STAR, LookupPopup

popup, window = LookupPopup(study=study), LookupHistoryWindow(study=study)
history.add(done.text, done.translation, done.language, done.into, done.hidden)
popup.show_state(done)
popup.star.click()
if mode == "off":
    popup._buttons[NO_STAR].click()
study.load()
window.show_lookups(study.lookups())
window._show(study.lookups())
window.search.setText(text.split()[0])
window._fill()
print(len(window.entries), popup.star.is_on(), flush=True)
sounds = []


class QuietPlayer:
    # Takes the sound as Windows' player would, and plays nothing
    def __init__(self, like):
        pass

    def play(self, samples):
        sounds.append(len(samples))

    def waiting(self):
        return 0

    def close(self):
        pass


changes = queue.Queue()
reader = Reader(OwnVoice(), changes.put, lambda: None, open_player=QuietPlayer)
for language, words in ((done.language, done.text), (done.into, done.translation)):
    reader.read(language, words, language, slowly=False)
    while changes.get(timeout=20.0) is not None:
        pass
if voice := os.environ.get("NATURAL_VOICE"):
    from realtime_subtitles.app.natural_voice import NaturalEnglish
    from realtime_subtitles.recognition import models
    from realtime_subtitles.speech import reader as reader_module

    models.model_dir = lambda spec: Path(voice)
    reader_module.FIRST_PATIENCE_SECONDS = reader_module.PATIENCE_SECONDS = 50.0  # a busy PC must not hand this over to Windows' voice: it is not what is tested
    reader = Reader(OwnVoice(), changes.put, lambda: None, open_player=QuietPlayer, natural=NaturalEnglish(True))
    reader.read("natural", text.split(" \u6591")[0], "en", slowly=False)  # the English phrase, before the Chinese one
    while changes.get(timeout=60.0) is not None:
        pass
print(len(sounds), flush=True)
time.sleep(1.0)  # the lookups file written (saving on), and the connection kept warm a few times
print("translated", flush=True)
print(json.dumps(sorted(reached)), flush=True)
if mode == "crash":
    time.sleep(60)  # killed here, the lookup done
lookups.close()
print("stopped", flush=True)
"""


def holders(folder: Path, needles) -> list[str]:
    """The files under folder that hold any needle, as UTF-8 or UTF-16."""
    found = []
    for path in folder.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            if any(needle.encode(encoding) in raw for needle in needles for encoding in ("utf-8", "utf-16-le")
                   for raw in (data, data.lower())):
                found.append(path.relative_to(folder).as_posix())
    return sorted(found)


def answer(record):
    """Microsoft's replies: a translation that keeps the marker it was sent; the language list, with its ETag.

    A text sent without its language is said to be in the one asked for, so it is sent once more, the other way."""
    if record["method"] == "POST":
        [asked] = record["body"]["inputs"]
        into = asked["targets"][0]["language"]
        found = {} if "language" in asked else {"detectedLanguage": {"language": into, "score": 1.0}}
        return 200, {}, {"value": [{**found, "translations": [{"text": f"译文：{asked['text']}", "language": into}]}]}
    return 200, {"ETag": '"languages-1"'}, {"translation": {}}


def screen_files() -> list[str]:
    """The files that read a picture, from this PC's data folder."""
    finder, reader = models.screen_models()
    if any(models.quick_check(spec, models.model_dir(spec)) for spec in (finder, reader)):
        pytest.skip("the models that read a screen are not in the data folder")
    letters = models.model_dir(reader)
    return [str(finder.path_of(models.model_dir(finder), "finder")), str(reader.path_of(letters, "reader")),
            str(reader.path_of(letters, "characters"))]


def voice_folder() -> str:
    """Where the natural voice is, if it is on this PC; the variable lets a check use one not yet in the data folder."""
    folder = Path(os.environ.get("NATURAL_VOICE", models.model_dir(models.voice_model())))
    return "" if models.quick_check(models.voice_model(), folder) else str(folder)


@pytest.mark.parametrize("mode, screen", [("off", False), ("on", False), ("crash", False), ("off", True), ("crash", True)])
def test_a_lookup_reaches_only_the_translator_and_no_file_but_the_lookups_file(tmp_path, mode, screen):
    from_screen = screen_files() if screen else []
    roots = {name: tmp_path / name for name in ("appdata", "localappdata", "temp")}
    for folder in roots.values():
        folder.mkdir()
    save = tmp_path / "save"
    save.mkdir()  # a chosen folder that exists; a missing one moves the file to the default (SF3)
    env = {**os.environ, "APPDATA": str(roots["appdata"]), "LOCALAPPDATA": str(roots["localappdata"]),
           "TEMP": str(roots["temp"]), "TMP": str(roots["temp"]), "PYTHONIOENCODING": "utf-8", "NATURAL_VOICE": (voice := voice_folder()),
           "NO_PROXY": "127.0.0.1"}  # straight to the stub: Windows' proxy setting would carry it otherwise
    env.pop("RTS_DATA_DIR", None)  # logs go to the fresh %LOCALAPPDATA%
    server = StubServer(answer, keep_alive=True)
    child = subprocess.Popen([sys.executable, "-c", CHILD, server.url, mode, str(save), KEY, TEXT, *from_screen],
                             stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env)
    try:
        assert child.stdout.readline().split() == ["1", str(mode != "off")]  # found by the search; starred or not
        readings = int(child.stdout.readline())  # 0 on a PC whose Windows has no such voice
        assert child.stdout.readline().strip() == "translated"  # else the searches below prove nothing
        reached = json.loads(child.stdout.readline())
        if mode != "crash":
            assert child.stdout.readline().strip() == "stopped"
    finally:
        child.kill()
        child.wait()
        server.close()

    stub = server.url.removeprefix("http://")
    assert stub in reached and set(reached) <= {stub, "name 127.0.0.1"}  # the translator's address, and nowhere else
    posts = [record for record in server.records if record["method"] == "POST"]
    warm_ups = [record for record in server.records if record["method"] == "GET"]
    assert [post["path"] for post in posts] == ["/translate", "/translate"]  # both ways (issue #2, PRD F4)
    for post in posts:
        sent = json.dumps(post["body"], ensure_ascii=False)
        assert all(phrase in sent for phrase in PHRASES) and not any(part in sent for part in HIDDEN)
        assert post["headers"]["Ocp-Apim-Subscription-Key"] == KEY  # the key really was used
    assert warm_ups and all(record["path"] == "/languages" and record["body"] is None
                            and "Ocp-Apim-Subscription-Key" not in record["headers"] for record in warm_ups)

    written = sorted(path.relative_to(tmp_path).as_posix() for folder in roots.values()
                     for path in folder.rglob("*") if path.is_file())
    logs = "".join(path.read_text(encoding="utf-8") for path in roots["localappdata"].rglob("*.log"))
    assert logs.count("reading_ended") == 2 + bool(voice) and ("natural_voice_loaded" in logs) == bool(voice)
    assert "natural_voice_failed" not in logs and (readings >= 1 or "reading_failed" in logs)
    assert any(name.endswith(".log") for name in written) and "appdata/RealtimeSubtitles/settings.json" in written
    assert "appdata/RealtimeSubtitles/usage.json" in written  # the lookup was counted
    if screen:
        assert "screen_read" in logs
        assert {Path(name).suffix for name in written} <= {".log", ".json"}  # no picture, whole or in pieces
    cards = [] if mode == "off" else ["RealtimeSubtitles/lookup_cards.json"]  # a star, kept while saving is on
    assert {name: holders(folder, PHRASES) for name, folder in roots.items()} == \
        {name: cards if name == "appdata" else [] for name in roots}
    assert {name: holders(folder, HIDDEN + (KEY,)) for name, folder in roots.items()} == {name: [] for name in roots}
    if mode == "off":
        assert list(save.rglob("*")) == []
    else:
        saved = holders(save, PHRASES)
        assert len(saved) == 1 and saved[0].startswith("lookups_")  # the lookups file alone
        assert holders(save, HIDDEN + (KEY,)) == []  # the card stayed hidden there, as [hidden]
