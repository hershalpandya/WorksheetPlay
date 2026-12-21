"""Provider-neutral contract for offline read-aloud speech synthesis and transcription.

Commands in `read_aloud.py` depend only on `SpeechEngine` and `Heard`, never on a provider's
HTTP request shapes or billing rules. Gemini is the default engine (`gemini_speech.GeminiEngine`);
a future self-hosted engine (such as Qwen TTS on a home server) implements this same protocol.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from jsonio import DataError
from language_packs import SpeechLanguage


class NoVerdict(DataError):
    """The engine answered without a transcript, so nothing is known about the clip."""


@dataclass(frozen=True)
class Heard:
    """One transcribed clip with an optional detected BCP-47 primary language subtag."""

    text: str
    language: str | None = None
    # `(spoken words, primary language)` for each number or symbol heard; None when the engine
    # cannot report them, so the clip cannot pass the spoken-words check.
    numbers: tuple[tuple[str, str], ...] | None = None


class SpeechEngine(Protocol):
    """Capabilities a speech backend provides to `read_aloud.py`."""

    name: str
    default_tts_model: str
    tts_models: tuple[str, ...]
    default_stt_model: str
    default_language_check_model: str

    def live_settings(self, language: SpeechLanguage, model: str | None = None) -> dict[str, str]:
        """Settings dict stamped on clips synthesized live in `language`."""
        ...

    def batch_settings(self, language: SpeechLanguage, model: str | None = None) -> dict[str, str]:
        """Settings dict stamped on clips synthesized via batch jobs in `language`."""
        ...

    def accepted_settings(self, language: SpeechLanguage) -> list[dict[str, str]]:
        """Every settings record an approved clip from this engine in `language` may carry."""
        ...

    def synthesize_group(
        self,
        group: list[str],
        language: SpeechLanguage,
        model: str,
        *,
        max_budget_usd: float | None = None,
        service_tier: str = "flex",
        rpm_override: float | None = None,
        allow_split: bool = True,
    ) -> list[tuple[bytes, str]]:
        """Synthesize one group of texts in `language`; return `(wav_bytes, used_model)` per text."""
        ...

    def transcribe_group(
        self,
        clips: list[Path],
        language: SpeechLanguage | None,
        model: str,
        *,
        max_budget_usd: float | None = None,
        service_tier: str = "flex",
        rpm_override: float | None = None,
    ) -> list[Heard]:
        """Transcribe `clips`. `language=None` means unhinted detection reporting `Heard.language`."""
        ...


_REGISTRY: dict[str, Callable[[], SpeechEngine]] = {}


def register_engine(name: str, factory: Callable[[], SpeechEngine]) -> None:
    """Register a named speech engine factory."""
    _REGISTRY[name] = factory


def available_engines() -> tuple[str, ...]:
    """Registered speech engine names."""
    return tuple(sorted(_REGISTRY))


def get_engine(name: str) -> SpeechEngine:
    """Instantiate a registered speech engine by name."""
    try:
        return _REGISTRY[name]()
    except KeyError:
        known = ", ".join(available_engines()) or "(none)"
        raise DataError(f"Unknown speech engine {name!r}; expected one of: {known}") from None
