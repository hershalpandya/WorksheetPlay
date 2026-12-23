"""Gemini speech backend: TTS (`v1beta/interactions`, `:generateContent`) and STT (`:generateContent`).

Implements `speech_engine.SpeechEngine` with Gemini's request schemas, Free -> Paid Flex/Batch
cost ladder, per-minute pacing, and 429/503 retries.
"""

import base64
import io
import json
import re
import sys
import time
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, cast
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from audio_clip import split_speech, too_long, wav_seconds
from gemini_credentials import Tier, available_keys
from gemini_limits import (
    BudgetTracker,
    LimitError,
    classify_429,
    default_rpm,
    estimate_stt_usd,
    estimate_tts_usd,
    mark_spent,
    record_request,
    remaining_today,
    supports_free_tier,
    wait_for_slot,
)
from jsonio import DataError
from language_packs import SpeechLanguage, language_code
from speech_engine import Heard, NoVerdict, register_engine

GEMINI = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.8-flash-lite-tts"
FLASH_MODEL = "gemini-3.8-flash-tts"
TTS_CHAIN = (
    DEFAULT_MODEL,
    FLASH_MODEL,
)  # cheapest first; the next one takes over when a budget is used
VOICE = "Kore"
AUDIO_FORMAT = "mp3"
AUDIO_BITRATE = "48"

TRANSCRIBE_MODEL = "gemini-3.5-flash-lite"
TRANSCRIBE_CHAIN = (TRANSCRIBE_MODEL, "gemini-3.8-flash")
TRANSCRIBE_DEDICATED_MODEL = "gemini-transcribe-1"
TRANSCRIBE_GROUP = 8
LANGUAGE_CHECK_MODEL = "gemini-3.5-flash-lite"
LANGUAGE_CHECK_CHAIN = (LANGUAGE_CHECK_MODEL, "gemini-3.8-flash")

LANGUAGE_CHECK_PROMPT = (
    "Listen carefully to the pronunciation and accent of this audio clip without assuming any "
    "expected language. Transcribe verbatim what is actually spoken, writing EVERY number, symbol "
    "and letter as the words actually pronounced, never as digits or symbols (e.g. 'five plus "
    "five equals ten' or 'cinq plus cinq égale dix', never '5 + 5 = 10'), in the language and "
    "spelling it sounds like (e.g. English 'else' or 'east', French 'elles', Dutch 'want'). "
    "Return the BCP-47 primary language code ('fr', 'nl', 'en', etc.) of the spoken "
    "pronunciation as 'language'. Then list in 'numbers' each number or symbol you heard, in "
    "order, giving the words as pronounced ('spoken') and the BCP-47 primary language code it was "
    "pronounced in ('language'). Always give languages as lowercase BCP-47 primary codes such as 'fr', 'nl' or 'en', never as names; use an empty list when no number or symbol is spoken."
)

PAUSE = " <long pause> "
RETRIES = 5
MAX_RETRY_WAIT_SECONDS = 600

ServiceTier = Literal["flex", "standard"]
SERVICE_TIERS: tuple[ServiceTier, ...] = ("flex", "standard")
DEFAULT_PAID_SERVICE_TIER: ServiceTier = "flex"

rpm_override: float | None = None
next_start: dict[tuple[Tier, str], float] = {}


class DailyLimitSpent(DataError):
    """Gemini reported a model's daily quota spent on a tier."""


def set_rpm(rpm: float) -> None:
    """Pace every request at rpm a minute instead of the stored default, retries counted."""
    global rpm_override
    if rpm <= 0:
        raise DataError("--rpm must be a positive number of requests per minute")
    rpm_override = rpm


def pace_request(model: str, tier: Tier = "paid") -> None:
    """Wait for the model's next slot on `tier`, then count the request against its daily budget."""
    rpm = rpm_override if rpm_override is not None else default_rpm(model, tier=tier)
    slot_key = (tier, model)
    next_start[slot_key] = wait_for_slot(model, 60 / rpm, next_start.get(slot_key, 0.0), tier=tier)
    record_request(model, tier=tier)


def live_keys(models: tuple[str, ...]) -> list[tuple[Tier, str]]:
    """Configured `(tier, key)` pairs: Free tier first when any model supports it, then Paid."""
    return available_keys(allow_free=any(supports_free_tier(model) for model in models))


def pick_model(chain: tuple[str, ...], tier: Tier = "paid") -> str:
    """Return the first model in `chain` that still has daily requests left on `tier`."""
    for model in chain:
        if remaining_today(model, tier=tier) > 0:
            return model
    raise LimitError(
        f"No speech request is left today on {', '.join(chain)} ({tier}). Gemini resets at "
        "midnight Pacific time (9:00 in Belgium); `read_aloud.py plan` shows the budget."
    )


def pick_target(
    chain: tuple[str, ...],
    keys: list[tuple[Tier, str]],
    exhausted: set[tuple[Tier, str]] | None = None,
) -> tuple[Tier, str, str]:
    """Return the cheapest `(tier, key, model)` with daily quota remaining."""
    skip = exhausted or set()
    for tier, key in keys:
        for model in chain:
            if tier == "free" and not supports_free_tier(model):
                continue
            if (tier, model) in skip:
                continue
            if remaining_today(model, tier=tier) > 0:
                return tier, key, model
    tiers = "/".join(tier for tier, _key in keys)
    raise LimitError(
        f"No speech request is left today on {', '.join(chain)} ({tiers}). Gemini resets at "
        "midnight Pacific time (9:00 in Belgium); `read_aloud.py plan` shows the budget."
    )


def wait_to_retry(delay: float, model: str | None = None, tier: Tier = "paid") -> None:
    if delay > MAX_RETRY_WAIT_SECONDS:
        if model:
            mark_spent(model, tier=tier)
        raise DailyLimitSpent(
            f"Gemini asks for a {delay / 3600:.1f} h wait: the daily {tier}-tier request limit is"
            " spent. Resume after the reset or use another model/tier (see the gemini-calls skill)."
        )
    print(f"Gemini rate limit: waiting {delay:.0f} seconds", file=sys.stderr, flush=True)
    time.sleep(delay)


def retry_delay(error: HTTPError) -> float:
    """Return the retry wait seconds parsed from a Gemini HTTP error."""
    return classify_429(error).retry_seconds


def _handle_flex_503(attempt: int, active_service: ServiceTier, label: str) -> ServiceTier | None:
    """Handle a Flex 503 capacity shed: return the next service tier to retry, or None."""
    if active_service != "flex" or attempt >= RETRIES - 1:
        return None
    if attempt >= RETRIES - 2:
        print(
            f"Gemini Flex busy: falling back to Paid Standard for {label}",
            file=sys.stderr,
            flush=True,
        )
        return "standard"
    backoff = 5 * (2**attempt)
    print(f"Gemini Flex busy: waiting {backoff} seconds", file=sys.stderr, flush=True)
    time.sleep(backoff)
    return "flex"


def _post_with_retry[T](
    *,
    url: str,
    key: str,
    model: str,
    tier: Tier,
    service_tier: ServiceTier,
    label: str,
    budget: BudgetTracker | None,
    extra_standard_usd: float,
    upgrade_description: str,
    flex_timeout: int,
    standard_timeout: int,
    make_body: Callable[[ServiceTier], dict[str, Any]],
    parse_response: Callable[[dict[str, Any]], T],
    on_http_error: Callable[[HTTPError], DataError],
    on_429_exhausted: Callable[[HTTPError, Any], DataError],
    on_network_error: Callable[[Exception], DataError],
    transient_http_codes: tuple[int, ...] = (),
    retry_network_errors: bool = False,
) -> T:
    """POST to Gemini with Flex 503->Standard budget upgrade, 429 classification, and retries."""
    active_service: ServiceTier = service_tier if tier == "paid" else "standard"
    extra_reserved = False
    empty_answers = 0
    try:
        for attempt in range(RETRIES):
            pace_request(model, tier=tier)
            request = Request(
                url,
                data=json.dumps(make_body(active_service)).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
            )
            timeout = flex_timeout if active_service == "flex" else standard_timeout
            try:
                with urlopen(request, timeout=timeout) as response:
                    result: dict[str, Any] = json.load(response)
                return parse_response(result)
            except HTTPError as error:
                if error.code == 503:
                    next_service = _handle_flex_503(attempt, active_service, label)
                    if next_service is not None:
                        if (
                            next_service == "standard"
                            and active_service == "flex"
                            and budget is not None
                            and extra_standard_usd > 0
                            and not extra_reserved
                        ):
                            budget.upgrade_reserve(
                                extra_standard_usd, description=upgrade_description
                            )
                            extra_reserved = True
                        active_service = next_service
                        continue
                if error.code == 429:
                    info = classify_429(error)
                    if info.is_daily_or_exhausted:
                        mark_spent(model, tier=tier)
                        raise DailyLimitSpent(f"{tier} tier {model}: {info.summary}") from error
                    if attempt == RETRIES - 1:
                        raise on_429_exhausted(error, info) from error
                    print(info.summary, file=sys.stderr, flush=True)
                    wait_to_retry(info.retry_seconds, model, tier=tier)
                    continue
                if error.code not in transient_http_codes or attempt == RETRIES - 1:
                    raise on_http_error(error) from error
                wait_to_retry(retry_delay(error), model, tier=tier)
            except NoVerdict:
                # A model that refuses a clip refuses it again; more tries only wait and cost.
                empty_answers += 1
                if empty_answers == 2 or attempt == RETRIES - 1:
                    raise
                print(f"{label}: empty answer, asking once more", file=sys.stderr, flush=True)
            except (URLError, TimeoutError, ValueError, KeyError, IndexError) as error:
                if not retry_network_errors or attempt == RETRIES - 1:
                    raise on_network_error(error) from error
                print(f"Transcription retry: {type(error).__name__}", file=sys.stderr, flush=True)
        raise AssertionError("unreachable")
    except DailyLimitSpent:
        if extra_reserved and budget is not None:
            budget.refund(extra_standard_usd, tier="paid", count_request=False)
        raise


def interaction_body(
    text: str, model: str, service_tier: ServiceTier, language: SpeechLanguage
) -> dict[str, Any]:
    """Build a live `v1beta/interactions` TTS request carrying `language.speech_code`."""
    body: dict[str, Any] = {
        "model": model,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [{"type": "speech_metadata", "style": language.style}],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {
            "speech_config": [{"voice": VOICE, "language": language.speech_code}]
        },
    }
    if service_tier == "flex":
        body["service_tier"] = "flex"
    return body


def speech_request(text: str, language: SpeechLanguage) -> dict[str, Any]:
    """One Batch TTS row: bare text plus `speechConfig.languageCode` (no style line)."""
    return {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "languageCode": language.speech_code,
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}},
            },
        },
    }


def extract_wav(result: dict[str, Any]) -> bytes:
    try:
        audio = next(
            part["data"]
            for step in result["steps"]
            for part in step.get("content", [])
            if "data" in part
        )
        return base64.b64decode(audio)
    except (StopIteration, KeyError, TypeError, ValueError) as error:
        raise DataError("Gemini did not return audio; try again later") from error


def batch_wav(row: dict[str, Any]) -> bytes:
    parts = (
        part
        for candidate in row["response"]["candidates"]
        for part in candidate.get("content", {}).get("parts", [])
    )
    inline = next(part["inlineData"] for part in parts if "inlineData" in part)
    data = base64.b64decode(inline["data"], validate=True)
    if data.startswith(b"RIFF"):
        return data
    if not inline["mimeType"].lower().startswith(("audio/l16", "audio/pcm")) or len(data) % 2:
        raise DataError("Unexpected Gemini Batch audio format")
    rate = re.search(r"rate=(\d+)", inline["mimeType"])
    output = io.BytesIO()
    with wave.open(output, "wb") as target:
        target.setparams((1, 2, int(rate[1]) if rate else 24000, 0, "NONE", "not compressed"))
        target.writeframes(data)
    return output.getvalue()


def synthesize(
    text: str,
    key: str,
    model: str = DEFAULT_MODEL,
    *,
    language: SpeechLanguage,
    tier: Tier = "paid",
    service_tier: ServiceTier = "standard",
    budget: BudgetTracker | None = None,
    extra_standard_usd: float = 0.0,
) -> bytes:
    """Return Gemini's WAV for the text. Flex applies only on Paid tier (50% off Standard)."""
    result = _post_with_retry(
        url=GEMINI,
        key=key,
        model=model,
        tier=tier,
        service_tier=service_tier,
        label="this request",
        budget=budget,
        extra_standard_usd=extra_standard_usd,
        upgrade_description=f"TTS {model} (standard fallback)",
        flex_timeout=600,
        standard_timeout=300,
        make_body=lambda svc: interaction_body(text, model, svc, language),
        parse_response=lambda data: data,
        on_http_error=lambda err: DataError(f"Gemini returned HTTP {err.code}"),
        on_429_exhausted=lambda err, _info: DataError(f"Gemini returned HTTP {err.code}"),
        on_network_error=lambda _err: DataError("Could not reach Gemini"),
    )
    return extract_wav(result)


def _normalize_keys(key_or_keys: str | list[tuple[Tier, str]]) -> list[tuple[Tier, str]]:
    if isinstance(key_or_keys, str):
        return [("paid", key_or_keys)]
    return key_or_keys


def _run_on_ladder[T](
    chain: tuple[str, ...],
    keys: list[tuple[Tier, str]],
    exhausted: set[tuple[Tier, str]],
    service_tier: ServiceTier,
    budget: BudgetTracker | None,
    *,
    estimate_fn: Callable[[str, Tier, Literal["standard", "flex", "batch"]], float],
    label_prefix: str,
    invoke: Callable[[Tier, str, str, ServiceTier, BudgetTracker | None, float], T],
) -> tuple[T, str]:
    """Run a Gemini call down the Free -> Paid tier/model ladder, tracking budget."""
    while True:
        tier, key, model = pick_target(chain, keys, exhausted=exhausted)
        effective_service: ServiceTier = service_tier if tier == "paid" else "standard"
        est = estimate_fn(model, tier, effective_service)
        extra_std = (
            estimate_fn(model, tier, "standard") - est
            if tier == "paid" and effective_service == "flex"
            else 0.0
        )
        if budget is not None:
            budget.reserve(
                est, tier=tier, description=f"{label_prefix} {model} ({effective_service})"
            )
        try:
            return invoke(tier, key, model, effective_service, budget, extra_std), model
        except DailyLimitSpent as error:
            if budget is not None:
                budget.refund(est, tier=tier)
            exhausted.add((tier, model))
            mark_spent(model, tier=tier)
            print(f"{error}; trying next available tier/model", file=sys.stderr, flush=True)


def _synthesize_with_failover(
    text: str,
    keys: list[tuple[Tier, str]],
    chain: tuple[str, ...],
    service_tier: ServiceTier,
    budget: BudgetTracker | None = None,
    *,
    language: SpeechLanguage,
    texts_for_estimate: list[str] | None = None,
) -> tuple[bytes, str]:
    """Call `synthesize`, moving down the tier/model ladder on a spent daily limit."""
    sample = texts_for_estimate or [text]

    def _call(
        tier: Tier,
        key: str,
        model: str,
        effective_service: ServiceTier,
        tracker: BudgetTracker | None,
        extra_std: float,
    ) -> bytes:
        extra: dict[str, Any] = (
            {"budget": tracker, "extra_standard_usd": extra_std}
            if tracker is not None and extra_std > 0
            else {}
        )
        return synthesize(
            text, key, model, language=language, tier=tier, service_tier=effective_service, **extra
        )

    return _run_on_ladder(
        chain,
        keys,
        set(),
        service_tier,
        budget,
        estimate_fn=lambda m, t, mode: estimate_tts_usd(sample, m, tier=t, mode=mode),
        label_prefix="TTS",
        invoke=_call,
    )


def synthesize_group(
    group: list[str],
    key: str | list[tuple[Tier, str]],
    chain: tuple[str, ...],
    *,
    language: SpeechLanguage,
    service_tier: ServiceTier = "standard",
    budget: BudgetTracker | None = None,
    allow_split: bool = True,
) -> list[tuple[bytes, str]]:
    """One call for the group; if it can't be cut cleanly, split it in halves (unless `allow_split=False`)."""
    keys = _normalize_keys(key)
    if len(group) == 1:
        for _attempt in range(2):
            audio, model = _synthesize_with_failover(
                group[0],
                keys,
                chain,
                service_tier,
                budget,
                language=language,
                texts_for_estimate=group,
            )
            if not too_long(group[0], wav_seconds(audio)):
                return [(audio, model)]
            print(f"Too long for its text, once more: {group[0]!r}", file=sys.stderr, flush=True)
        raise DataError(f"Gemini read more than the text twice: {group[0]!r}")
    attempts = 1 if allow_split else 2
    for attempt in range(attempts):
        heard, model = _synthesize_with_failover(
            PAUSE.join(group),
            keys,
            chain,
            service_tier,
            budget,
            language=language,
            texts_for_estimate=group,
        )
        try:
            pieces = split_speech(heard, group)
            if any(
                too_long(text, wav_seconds(piece))
                for text, piece in zip(group, pieces, strict=True)
            ):
                raise DataError("A cut piece is too long for its text")
            print(f"One call for {len(group)} texts", file=sys.stderr, flush=True)
            return [(piece, model) for piece in pieces]
        except DataError as error:
            if not allow_split:
                if attempt + 1 < attempts:
                    print(
                        f"{error}: retrying carrier cut for {group[-1]!r}",
                        file=sys.stderr,
                        flush=True,
                    )
                    continue
                raise DataError(
                    f"Could not isolate carrier-anchored speech for {group[-1]!r}"
                ) from error
            print(f"{error}: splitting {len(group)} texts", file=sys.stderr, flush=True)
            middle = len(group) // 2
            return synthesize_group(
                group[:middle],
                keys,
                chain,
                language=language,
                service_tier=service_tier,
                budget=budget,
            ) + synthesize_group(
                group[middle:],
                keys,
                chain,
                language=language,
                service_tier=service_tier,
                budget=budget,
            )
    raise AssertionError("unreachable")


def chain_for(model: str) -> tuple[str, ...]:
    if model == "auto":
        return TTS_CHAIN
    if model not in TTS_CHAIN:
        raise DataError(f"Unsupported speech model: {model}")
    return (model,)


def transcribe_chain_for(model: str) -> tuple[str, ...]:
    """Return the STT fallback ladder starting at `model` (cheapest first)."""
    if model in ("auto", TRANSCRIBE_MODEL):
        return TRANSCRIBE_CHAIN
    return (model,)


def _thinking_config(model: str) -> dict[str, Any]:
    """Return the lowest-latency thinkingConfig accepted by `model`."""
    if model == TRANSCRIBE_MODEL:
        return {"thinkingLevel": "minimal"}
    return {"thinkingBudget": 0}


def language_check_request(
    clip: Path,
    *,
    service_tier: ServiceTier = "standard",
    model: str = LANGUAGE_CHECK_MODEL,
) -> dict[str, Any]:
    """Build a 1-clip unhinted `:generateContent` request returning `{transcript, language}`."""
    if model == TRANSCRIBE_DEDICATED_MODEL:
        return transcribe_v1_request(clip, None, service_tier=service_tier)
    audio = base64.b64encode(clip.read_bytes()).decode()
    body: dict[str, Any] = {
        "contents": [
            {
                "parts": [
                    {"text": LANGUAGE_CHECK_PROMPT},
                    {"inline_data": {"mime_type": "audio/mpeg", "data": audio}},
                ]
            }
        ],
        "generationConfig": {
            "thinkingConfig": _thinking_config(model),
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "transcript": {"type": "STRING"},
                    "language": {"type": "STRING"},
                    "numbers": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "spoken": {"type": "STRING"},
                                "language": {"type": "STRING"},
                            },
                            "required": ["spoken", "language"],
                        },
                    },
                },
                "required": ["transcript", "language", "numbers"],
            },
        },
    }
    if service_tier == "flex":
        body["serviceTier"] = "flex"
    return body


def transcribe_v1_request(
    clip: Path,
    language: SpeechLanguage | None,
    *,
    service_tier: ServiceTier = "standard",
) -> dict[str, Any]:
    """Build a `gemini-transcribe-1:generateContent` request for one clip."""
    audio = base64.b64encode(clip.read_bytes()).decode()
    body: dict[str, Any] = {
        "contents": [{"parts": [{"inline_data": {"mime_type": "audio/mpeg", "data": audio}}]}],
        "generationConfig": {
            "audioTranscriptionConfig": {
                "languageCodes": [language.speech_code] if language is not None else [],
                "mode": "VERBATIM",
            }
        },
    }
    if service_tier == "flex":
        body["serviceTier"] = "flex"
    return body


def transcribe_request(
    clips: list[Path],
    language: SpeechLanguage | None,
    *,
    service_tier: ServiceTier = "standard",
    model: str = TRANSCRIBE_MODEL,
) -> dict[str, Any]:
    """Build a GenerateContentRequest for word-for-word transcription or spoken-language check."""
    if model == TRANSCRIBE_DEDICATED_MODEL:
        if len(clips) != 1:
            raise DataError(f"{TRANSCRIBE_DEDICATED_MODEL} accepts 1 clip per request")
        return transcribe_v1_request(clips[0], language, service_tier=service_tier)
    if language is None:
        if len(clips) != 1:
            raise DataError("Unhinted spoken-language check sends 1 clip per request")
        return language_check_request(clips[0], service_tier=service_tier, model=model)

    parts: list[dict[str, Any]] = [{"text": language.transcribe_prompt}]
    for number, clip in enumerate(clips, 1):
        audio = base64.b64encode(clip.read_bytes()).decode()
        parts += [
            {"text": language.clip_heading.format(number=number)},
            {"inline_data": {"mime_type": "audio/mpeg", "data": audio}},
        ]
    body: dict[str, Any] = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "thinkingConfig": _thinking_config(model),
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
                "minItems": len(clips),
                "maxItems": len(clips),
            },
        },
    }
    if service_tier == "flex":
        body["serviceTier"] = "flex"
    return body


def parse_transcript_response(result: dict[str, Any], count: int) -> list[str]:
    text = "".join(
        part.get("text", "")
        for part in result["candidates"][0]["content"]["parts"]
        if not part.get("thought")
    )
    heard = json.loads(text)
    if not isinstance(heard, list) or len(heard) != count:
        raise ValueError("a transcript count that differs from the clip count")
    return [str(item).strip() for item in heard]


def parse_language_check_response(result: dict[str, Any]) -> Heard:
    candidate: dict[str, Any] = next(iter(result.get("candidates") or []), {})
    parts = candidate.get("content", {}).get("parts")
    if not parts:
        raise NoVerdict(f"no transcript ({candidate.get('finishReason', 'no candidates')})")
    text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
    parsed = json.loads(text)
    if not isinstance(parsed, dict) or "transcript" not in parsed or "language" not in parsed:
        raise ValueError("expected {transcript, language} JSON object")
    lang_raw = str(parsed["language"]).strip()
    primary = language_code(lang_raw) or None
    numbers: tuple[tuple[str, str], ...] | None = None
    if isinstance(parsed.get("numbers"), list):
        items = parsed["numbers"]
        if not all(
            isinstance(item, dict) and "spoken" in item and "language" in item for item in items
        ):
            raise ValueError("expected numbers as a list of {spoken, language} objects")
        numbers = tuple(
            (str(item["spoken"]).strip(), language_code(str(item["language"]))) for item in items
        )
    return Heard(text=str(parsed["transcript"]).strip(), language=primary, numbers=numbers)


def parse_transcribe_v1_response(result: dict[str, Any]) -> Heard:
    part = result["candidates"][0]["content"]["parts"][0]
    info = part.get("audioTranscription") or {}
    text = str(info.get("text", part.get("text", ""))).strip()
    lang_raw = info.get("languageCode")
    primary = str(lang_raw).strip().split("-")[0].casefold() if lang_raw else None
    return Heard(text=text, language=primary)


def transcribe_group(
    clips: list[Path],
    language: SpeechLanguage | None,
    model: str,
    api: str,
    *,
    tier: Tier = "paid",
    service_tier: ServiceTier = "standard",
    budget: BudgetTracker | None = None,
    extra_standard_usd: float = 0.0,
) -> list[Heard]:
    """Transcribe `clips` in one Gemini request; returns one `Heard` per clip."""
    first = clips[0].stem if clips else "clip"

    def _parse(result: dict[str, Any]) -> list[Heard]:
        if model == TRANSCRIBE_DEDICATED_MODEL:
            return [parse_transcribe_v1_response(result)]
        if language is None:
            return [parse_language_check_response(result)]
        return [Heard(text=item) for item in parse_transcript_response(result, len(clips))]

    return _post_with_retry(
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        key=api,
        model=model,
        tier=tier,
        service_tier=service_tier,
        label="language check" if language is None else "transcription",
        budget=budget,
        extra_standard_usd=extra_standard_usd,
        upgrade_description=f"STT {model} (standard fallback)",
        flex_timeout=600,
        standard_timeout=120,
        make_body=lambda svc: transcribe_request(clips, language, service_tier=svc, model=model),
        parse_response=_parse,
        on_http_error=lambda err: DataError(f"{first}…: transcription failed ({err.code})"),
        on_429_exhausted=lambda _err, info: DataError(f"{first}…: {info.summary}"),
        on_network_error=lambda err: DataError(f"{first}…: transcription failed ({err})"),
        transient_http_codes=(500, 502, 503, 504),
        retry_network_errors=True,
    )


class GeminiEngine:
    """SpeechEngine backed by Google's Gemini TTS and STT APIs."""

    name: str = "gemini"
    default_tts_model: str = DEFAULT_MODEL
    tts_models: tuple[str, ...] = TTS_CHAIN
    default_stt_model: str = TRANSCRIBE_MODEL
    default_language_check_model: str = LANGUAGE_CHECK_MODEL

    def live_settings(self, language: SpeechLanguage, model: str | None = None) -> dict[str, str]:
        return {
            "engine": self.name,
            "model": model or DEFAULT_MODEL,
            "voice": VOICE,
            "language": language.speech_code,
            "style": language.style,
            "audioformat": AUDIO_FORMAT,
            "audiobitrate": AUDIO_BITRATE,
        }

    def batch_settings(self, language: SpeechLanguage, model: str | None = None) -> dict[str, str]:
        return {
            "engine": self.name,
            "model": model or DEFAULT_MODEL,
            "voice": VOICE,
            "language": language.speech_code,
            "style": "",
            "audioformat": AUDIO_FORMAT,
            "audiobitrate": AUDIO_BITRATE,
        }

    def accepted_settings(self, language: SpeechLanguage) -> list[dict[str, str]]:
        """Current language-tagged records plus legacy untagged records (guarded by languageCheck)."""
        current = [
            {**base, "model": model}
            for base in (self.live_settings(language), self.batch_settings(language))
            for model in TTS_CHAIN
        ]
        legacy = [
            {
                "model": model,
                "voice": VOICE,
                "style": style,
                "audioformat": AUDIO_FORMAT,
                "audiobitrate": AUDIO_BITRATE,
            }
            for style in (language.style, "")
            for model in TTS_CHAIN
        ]
        return current + legacy

    def synthesize_group(
        self,
        group: list[str],
        language: SpeechLanguage,
        model: str = "auto",
        *,
        max_budget_usd: float | None = None,
        service_tier: str = DEFAULT_PAID_SERVICE_TIER,
        rpm_override: float | None = None,
        budget: BudgetTracker | None = None,
        keys: list[tuple[Tier, str]] | None = None,
        allow_split: bool = True,
    ) -> list[tuple[bytes, str]]:
        if rpm_override is not None:
            set_rpm(rpm_override)
        chain = chain_for(model)
        active_keys = keys if keys is not None else live_keys(chain)
        active_budget = budget if budget is not None else BudgetTracker(max_budget_usd)
        svc = cast(ServiceTier, service_tier)
        extra: dict[str, Any] = {} if allow_split else {"allow_split": False}
        return synthesize_group(
            group,
            active_keys,
            chain,
            language=language,
            service_tier=svc,
            budget=active_budget,
            **extra,
        )

    def transcribe_group(
        self,
        clips: list[Path],
        language: SpeechLanguage | None,
        model: str = "auto",
        *,
        max_budget_usd: float | None = None,
        service_tier: str = DEFAULT_PAID_SERVICE_TIER,
        rpm_override: float | None = None,
        budget: BudgetTracker | None = None,
        keys: list[tuple[Tier, str]] | None = None,
        exhausted: set[tuple[Tier, str]] | None = None,
    ) -> list[Heard]:
        if rpm_override is not None:
            set_rpm(rpm_override)
        chain = (
            LANGUAGE_CHECK_CHAIN
            if language is None and model in ("auto", LANGUAGE_CHECK_MODEL)
            else transcribe_chain_for(model)
        )
        active_keys = keys if keys is not None else live_keys(chain)
        active_budget = budget if budget is not None else BudgetTracker(max_budget_usd)
        active_exhausted = exhausted if exhausted is not None else set()
        svc = cast(ServiceTier, service_tier)
        total_seconds = sum(
            # Duration estimation for STT pricing; falls back gently on mocked fixtures.
            _safe_mp3_seconds(clip)
            for clip in clips
        )

        def _call(
            tier: Tier,
            key: str,
            picked_model: str,
            effective_service: ServiceTier,
            tracker: BudgetTracker | None,
            extra_std: float,
        ) -> list[Heard]:
            extra: dict[str, Any] = (
                {"budget": tracker, "extra_standard_usd": extra_std}
                if tracker is not None and extra_std > 0
                else {}
            )
            return transcribe_group(
                clips,
                language,
                picked_model,
                key,
                tier=tier,
                service_tier=effective_service,
                **extra,
            )

        heard, _ = _run_on_ladder(
            chain,
            active_keys,
            active_exhausted,
            svc,
            active_budget,
            estimate_fn=lambda m, t, mode: estimate_stt_usd(
                total_seconds, len(clips), m, tier=t, mode=mode
            ),
            label_prefix="LANG" if language is None else "STT",
            invoke=_call,
        )
        return heard


def _safe_mp3_seconds(path: Path) -> float:
    from audio_clip import mp3_seconds

    return mp3_seconds(path.read_bytes(), path)


def batch_group_size(model: str) -> int:
    """How many clips fit in one batch transcription row for ``model``."""
    return 1 if model == TRANSCRIBE_DEDICATED_MODEL else TRANSCRIBE_GROUP


def parse_batch_transcript_row(
    model: str, row_key: str, response: dict[str, Any], count: int
) -> list[str]:
    """Decode one batch transcription row for either the dedicated STT model or Gemini Flash."""
    if model == TRANSCRIBE_DEDICATED_MODEL:
        if count != 1:
            raise DataError(f"{row_key}: {TRANSCRIBE_DEDICATED_MODEL} expects 1 clip per row")
        return [parse_transcribe_v1_response(response).text]
    return parse_transcript_response(response, count)


def parse_batch_language_check_row(model: str, response: dict[str, Any]) -> Heard:
    """Decode one batch language-check row for either the dedicated STT model or Gemini Flash."""
    if model == TRANSCRIBE_DEDICATED_MODEL:
        return parse_transcribe_v1_response(response)
    return parse_language_check_response(response)


register_engine("gemini", GeminiEngine)
