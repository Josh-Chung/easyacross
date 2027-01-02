"""The recognition models the app knows, read from models.toml (RE1, RE5)."""

import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Iterable

from realtime_subtitles.infra import pinned
from realtime_subtitles.infra.paths import data_root
from realtime_subtitles.infra.pinned import PinnedFile
from realtime_subtitles.infra.settings import load_settings
from realtime_subtitles.recognition.engine import CHUNK_SECONDS, DETECT, EN_ZH

HUGGING_FACE = "https://huggingface.co/"
MODELS = "models"  # their folder inside the data folder
ARCHIVE_PIN = "archive sha256 "  # a release archive's revision: this, then its published SHA-256


@dataclass(frozen=True)
class ModelFile:
    role: str  # encoder, decoder, joiner or tokens; finder, reader or characters; model, voices, words, tokens
    remote_path: str
    local_name: str
    size: int
    sha256: str


@dataclass(frozen=True)
class ModelSpec:
    key: str
    name: str
    license: str
    source: str
    revision: str
    kind: str  # transducer, offline_transducer, sense_voice, vad, punctuation, text_finder, text_reader or voice
    model_type: str
    feature_dim: int
    language_guess: str
    files: tuple[ModelFile, ...]
    punctuation: str = ""  # key of the punctuation model a candidate needs
    vad: str = ""  # key of the voice activity detector a candidate needs
    finder: str = ""  # key of the model that finds the text a text reader reads
    chunk_seconds: float = CHUNK_SECONDS  # the audio the model takes at a time (RE2)
    lead_seconds: float = 0.0  # the audio it wants beyond a piece before it starts on it: the first step is this much longer
    blank_penalty: float = 0.0  # above 0, the model writes nothing less readily (sherpa-onnx)
    archive_size: int = 0  # above 0: the files come together in one release archive of this size
    replaces: str = ""  # key of the model this one took the place of
    languages: tuple[str, ...] = ()  # the spoken languages it can be told, by sherpa-onnx's codes; none: it takes no language
    read_every: float = 0.0  # re-read (recognition/rereading.py): seconds between readings; 0: READ_EVERY
    cut_after: float = 0.0  # re-read: seconds after which a phrase with no sentence end is cut; 0: LONG
    silence_around: float = 0.0  # re-read: seconds of silence the model needs on each side of a reading

    @property
    def told_at_load(self) -> bool:
        """Whether a loaded copy hears one language only, told as it loads."""
        return self.kind == "sense_voice"

    def path_of(self, folder: Path, role: str) -> Path:
        """Where the file with this role lives inside the model's folder."""
        return folder / next(file.local_name for file in self.files if file.role == role)


@cache
def _model_list() -> dict:
    """Read once: a file of the app itself, asked about at every click, and never changed by its readers."""
    return tomllib.loads(resources.files(__package__).joinpath("models.toml").read_text(encoding="utf-8"))


def model_keys() -> list[str]:
    """Every model in the list: candidates and the helper models they need."""
    return list(_model_list()["models"])


def shortlist() -> list[str]:
    """The PC test's candidates (RE3), the default first."""
    return list(_model_list()["shortlist"])


def load_model_spec(key: str | None = None) -> ModelSpec:
    """The named model, or the default one; an unknown name raises KeyError."""
    data = _model_list()
    key = key or data["default"]
    if key not in data["models"]:
        raise KeyError(f"unknown recognition model: {key}")
    entry = data["models"][key]
    return ModelSpec(
        key=key,
        name=entry["name"],
        license=entry["license"],
        source=entry["source"],
        revision=entry["revision"],
        kind=entry["kind"],
        model_type=entry.get("model_type", ""),
        feature_dim=entry.get("feature_dim", 0),
        language_guess=entry.get("language_guess", ""),
        files=tuple(ModelFile(**file) for file in entry["files"]),
        punctuation=entry.get("punctuation", ""),
        vad=entry.get("vad", ""),
        finder=entry.get("finder", ""),
        chunk_seconds=entry.get("chunk_seconds", CHUNK_SECONDS),
        lead_seconds=entry.get("lead_seconds", 0.0),
        blank_penalty=entry.get("blank_penalty", 0.0),
        archive_size=entry.get("archive_size", 0),
        replaces=entry.get("replaces", ""),
        languages=tuple(entry.get("languages", ())),
        read_every=entry.get("read_every", 0.0),
        cut_after=entry.get("cut_after", 0.0),
        silence_around=entry.get("silence_around", 0.0),
    )


def with_helpers(spec: ModelSpec) -> list[ModelSpec]:
    """The model, then the helper model it needs to run in the app: re-reading's voice detector, or a screen
    reader's finder."""
    return [spec] + [load_model_spec(key) for key in (spec.vad, spec.finder) if key]


def recognizers() -> list[ModelSpec]:
    """The models the app hears with: English and Chinese, the ones it re-reads, then the one of many languages."""
    data = _model_list()
    return [load_model_spec(key) for key in (data["default"], *data.get("reading", {}), data["many_languages"])]


def app_models() -> list[ModelSpec]:
    """Every model the app itself uses: its recognizers and their helper, each once, the ones that read a screen, and the
    voice that reads aloud."""
    speech = {helper.key: helper for spec in recognizers() for helper in with_helpers(spec)}
    return [*speech.values(), *screen_models(), voice_model()]


def voice_model() -> ModelSpec:
    """The natural voice that reads English lookups aloud (docs/natural-voice.md)."""
    return load_model_spec(_model_list()["voice"])


def screen_models() -> list[ModelSpec]:
    """The two that read the text in a picture of the screen: the finder, then the reader (docs/screen-lookup.md)."""
    return [load_model_spec(key) for key in _model_list()["screen"]]


def spoken_languages() -> tuple[str, ...]:
    """The languages a source can be told it speaks, besides English and Chinese together, and DETECT."""
    return load_model_spec(_model_list()["many_languages"]).languages


def is_reread(language: str) -> bool:
    """Whether a whole-sentence model hears this language, better than the model of many languages."""
    return any(language in languages for languages in _model_list().get("reading", {}).values())


def for_spoken(spoken: str, lighter: bool = False) -> tuple[ModelSpec, str]:
    """The model for what a source speaks -- EN_ZH, DETECT or one language's code -- and the language it is told.

    The default model hears English and Chinese without being told; a language a whole-sentence model hears goes
    to it, re-read; the model of many languages hears the rest, and detects one (issue #2, PRD F5). lighter: that
    one hears the re-read languages too (PRD F16)."""
    if spoken == EN_ZH:
        return load_model_spec(), ""
    for key, languages in _model_list().get("reading", {}).items():
        if spoken in languages and not lighter:
            return load_model_spec(key), spoken
    many = load_model_spec(_model_list()["many_languages"])
    if spoken != DETECT and spoken not in many.languages:
        raise ValueError(f"{spoken}: not a spoken language the app offers")
    return many, spoken


def heavy_mix(spoken: Iterable[str]) -> bool:
    """Whether the best models for these spoken languages are too large together for the memory target."""
    data = _model_list()
    keys = {for_spoken(one)[0].key for one in spoken}
    return len(keys) > 1 and data["default"] not in keys and any(key in keys for key in data["heavy"])


def default_root() -> Path:
    """Where the models are kept unless the user chose a folder: inside the data folder, outside the app (RE5)."""
    return data_root() / MODELS


def models_root() -> Path:
    """Where the models are kept: the folder chosen in the settings (issue #2, PRD F14), or default_root."""
    chosen = load_settings().get("speech_models", {}).get("folder", "")
    return Path(chosen) if chosen else default_root()


def model_dir(spec: ModelSpec) -> Path:
    """The model's own folder."""
    return models_root() / spec.key


def check_files(spec: ModelSpec, folder: Path) -> list[str]:
    """Every problem with the model's files; empty when all match their pins (RE5, infra/pinned.py)."""
    return pinned.problems(installed_files(spec), folder)


def quick_check(spec: ModelSpec, folder: Path) -> list[str]:
    """check_files by size alone: at once, whatever the files' length."""
    return [found for file in installed_files(spec) if (found := pinned.quick_problem(file, folder / file.name))]


def installed_files(spec: ModelSpec) -> list[PinnedFile]:
    """The model's files as they stand in its folder, with their pins."""
    return [PinnedFile(file.local_name, "", file.size, file.sha256) for file in spec.files]


def archived_files(spec: ModelSpec) -> dict[str, PinnedFile]:
    """For a model published as one archive: each file by its path inside it; empty for any other."""
    return {file.remote_path: pin for file, pin in zip(spec.files, installed_files(spec))} if spec.archive_size else {}


def download_files(spec: ModelSpec) -> list[PinnedFile]:
    """What to download for the model, each with its address, at the pinned revision (RE5, PK3).

    A Hugging Face model's files come from its repository at the pinned
    commit, one by one; a model published as one release file comes from that
    file. A model in a release archive is that one download, to be unpacked
    (archived_files); one whose archive has no pinned size is refused by name.
    """
    if spec.archive_size:
        return [PinnedFile(spec.source.rsplit("/", 1)[-1], spec.source, spec.archive_size,
                           spec.revision.removeprefix(ARCHIVE_PIN))]
    if spec.source.startswith(HUGGING_FACE):
        urls = [f"{spec.source}/resolve/{spec.revision}/{file.remote_path}" for file in spec.files]
    elif len(spec.files) == 1 and spec.source.endswith("/" + spec.files[0].remote_path):
        urls = [spec.source]
    else:
        raise ValueError(f"{spec.name} comes inside an archive with no pinned size, which the app cannot download")
    return [PinnedFile(file.local_name, url, file.size, file.sha256) for file, url in zip(spec.files, urls)]
