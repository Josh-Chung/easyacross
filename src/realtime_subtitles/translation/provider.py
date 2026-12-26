"""What every translation provider receives and returns, and how it fails.

A provider gets final subtitle text and nothing else (B1, TR1): the text, its
language, the language to translate into, and the last three finals as
context (TR5; the AI connectors use it, Microsoft does not). Each provider
turns its own client's errors into the four kinds below, so the translator
decides retries the same way for every provider (TR8).

A text whose language is not known (source "") carries the rule too (issue
#2, PRD F4). Microsoft translates it into target and says what it was in; an
AI model follows the rule itself and says which language it used.
"""

from dataclasses import dataclass
from typing import Protocol

from realtime_subtitles.translation.direction import Targets


@dataclass(frozen=True)
class TranslationRequest:
    text: str
    source: str  # the text's language, by its code in languages.toml; "": not known
    target: str  # with source "", the language to try first
    context: tuple[str, ...] = ()  # earlier finals, oldest first: context only, never translated
    lookup: bool = False  # selected text (#7), not a subtitle line: its own AI prompt, never context
    targets: Targets | None = None  # with source "": the rule


@dataclass(frozen=True)
class ProviderReply:
    text: str
    characters: int = 0  # what Microsoft bills (TR7)
    input_tokens: int = 0  # what an AI provider bills
    output_tokens: int = 0
    detected: str = ""  # the language Microsoft found the text in, when it was not told
    score: float = 0.0  # how sure it is of that, up to 1
    into: str | None = None  # the language an AI model says it used; "": none was needed; None: it did not say


class ProviderError(Exception):
    """A failed attempt that another attempt may fix: a timeout, a lost connection, a server error."""

    retry = True


class RateLimited(ProviderError):
    """429: too many requests; wait retry_after seconds (None: not given) before the next attempt."""

    def __init__(self, retry_after: float | None = None):
        super().__init__("rate limited")
        self.retry_after = retry_after


class QuotaExceeded(ProviderError):
    """The free monthly limit is used up (Microsoft 403001): translation pauses (TR7)."""

    retry = False


class KeyRejected(ProviderError):
    """The key is missing, wrong or not allowed (401, or a 403 that is not the free limit)."""

    retry = False


class Refused(ProviderError):
    """No translation, and another attempt would fail the same way: an AI model's refusal, an empty reply, a 400."""

    retry = False


class Provider(Protocol):
    name: str  # the settings name: "microsoft", "claude", "openai_compatible"
    label: str  # the name shown to the user: "Microsoft Translator", "Claude"

    def translate(self, request: TranslationRequest, timeout: float) -> ProviderReply:
        """One attempt, no retries of its own; raises a ProviderError (or any exception) on failure."""
