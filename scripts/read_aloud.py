#!/usr/bin/env python3
"""Generate Gemini TTS clips for review, or check the clips going into the APK."""

import argparse
import base64
import datetime
import io
import json
import re
import sys
import time
import uuid
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import gemini_batch
import languages
from app_registry import default_app_id, registry
from audio_clip import audio_digest, mp3_seconds, too_long, wav_seconds

# Named here as well so test_read_aloud can call and patch it on read_aloud.
from audio_clip import split_speech as split_speech
from gemini_credentials import Tier, api_key, available_keys, optional_api_key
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
from jsonio import DataError, fields, nonempty, read_json
from languages import SpeechLanguage

REPO = Path(__file__).resolve().parents[1]


def audio_dir(app_id: str | None = None) -> Path:
    """An app's approved clips: app/src/<flavor>/assets/audio."""
    return registry().app(app_id or default_app_id()).assets / "audio"


def in_app_audio(path: Path) -> bool:
    """Whether path is inside any app's approved clips, which only review may change."""
    return any(path.resolve().is_relative_to(audio_dir(app.id)) for app in registry().apps)


GEMINI = "https://generativelanguage.googleapis.com/v1beta/interactions"
# The language being voiced and checked: the default app's unless a command names another app;
# like the request pace, it is set once per run (`use_language`) rather than passed down to every
# Gemini call.
LANGUAGE: SpeechLanguage = languages.speech_for_app(default_app_id())
DEFAULT_MODEL = "gemini-3.8-flash-lite-tts"
FLASH_MODEL = "gemini-3.8-flash-tts"
SETTINGS = {
    "model": DEFAULT_MODEL,
    "voice": "Kore",
    "style": LANGUAGE.style,
    "audioformat": "mp3",
    "audiobitrate": "48",
}
# Batch rows carry no style: generateContent has no style annotation (see speech_request).
BATCH_SETTINGS = {**SETTINGS, "style": ""}


def settings(language: SpeechLanguage | None = None) -> dict[str, str]:
    """The live voice settings for a language: the shared voice with its own style line."""
    return {**SETTINGS, "style": (language or LANGUAGE).style}


def voice_settings(language: SpeechLanguage) -> list[dict[str, str]]:
    """Every settings record an approved clip in this language may carry."""
    return [
        {**base, "model": model}
        for base in (settings(language), BATCH_SETTINGS)
        for model in (DEFAULT_MODEL, FLASH_MODEL)
    ]


VOICE_SETTINGS = voice_settings(LANGUAGE)


def use_language(language: SpeechLanguage) -> None:
    """Voice and check this run's clips in this language."""
    global LANGUAGE
    LANGUAGE = language


# Texts read in one call, cut apart at the long pauses between them. Billing is per token, so
# batching saves calls (and rate limit), not money; a short batch keeps the cuts reliable.
BATCH_CHARACTERS = 600
PAUSE = " <long pause> "
RETRIES = 5
# The Gemini limits, the daily request budget and the shared pace live in gemini_limits.py.
# A run paces each model at its --rpm, or at 60% of the model's stored requests a minute.
TTS_CHAIN = (
    DEFAULT_MODEL,
    FLASH_MODEL,
)  # cheapest first; the next one takes over when a budget is used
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
    """The first model of the chain with requests left today on `tier`."""
    for model in chain:
        if remaining_today(model, tier=tier) > 0:
            return model
    raise LimitError(
        "No speech request is left today on " + ", ".join(chain) + ". The daily limit resets at "
        "midnight Pacific time (9:00 in Belgium); `read_aloud.py plan` shows the budget."
    )


def pick_target(
    chain: tuple[str, ...],
    keys: list[tuple[Tier, str]],
    *,
    exhausted: set[tuple[Tier, str]] | None = None,
) -> tuple[Tier, str, str]:
    """Pick `(tier, key, model)` trying Free tier first across `chain`, then Paid tier."""
    for tier, key in keys:
        for model in chain:
            if exhausted and (tier, model) in exhausted:
                continue
            if tier == "free" and not supports_free_tier(model):
                continue
            if remaining_today(model, tier=tier) > 0:
                return tier, key, model
    raise LimitError(
        "No speech request is left today on " + ", ".join(chain) + ". The daily limit resets at "
        "midnight Pacific time (9:00 in Belgium); `read_aloud.py plan` shows the budget."
    )


def check(audio_dir: Path, language: SpeechLanguage | None = None) -> None:
    manifest = read_json(audio_dir / "manifest.json")
    fields(manifest, {"required", "clips"}, set(), "audio manifest")
    required, clips = manifest["required"], manifest["clips"]
    if not isinstance(required, dict) or not isinstance(clips, dict):
        raise DataError("audio manifest: required and clips must be objects")

    expected = {"manifest.json"}
    for key, clip in clips.items():
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise DataError(f"{key!r}: invalid clip key")
        filename = f"{key}.mp3"
        expected.add(filename)
        fields(clip, {"text", "settings", "approval"}, set(), key)
        nonempty(clip["text"], key)
        if clip["settings"] not in voice_settings(language or LANGUAGE):
            raise DataError(f"{key}: unsupported voice settings")
        approval = clip["approval"]
        fields(approval, {"text", "settings", "by", "date", "sha256"}, set(), key)
        nonempty(approval["by"], key)
        nonempty(approval["date"], key)
        try:
            date = datetime.date.fromisoformat(approval["date"])
        except ValueError as error:
            raise DataError(f"{key}: expected an approval date in YYYY-MM-DD form") from error
        if date.isoformat() != approval["date"]:
            raise DataError(f"{key}: expected an approval date in YYYY-MM-DD form")
        path = audio_dir / filename
        audio = path.read_bytes()
        if (
            approval["text"] != clip["text"]
            or approval["settings"] != clip["settings"]
            or approval["sha256"] != audio_digest(audio, path)
        ):
            raise DataError(f"{key}: approval does not match the text, settings and audio")
        seconds = mp3_seconds(audio, path)
        if too_long(clip["text"], seconds):
            raise DataError(
                f"{key}: {seconds:.1f} s is too long for its text; it may speak a style line or"
                " another clip's words. Listen to it, then regenerate it."
            )

    for key, text in required.items():
        nonempty(text, key)
        if key not in clips or clips[key]["text"] != text:
            raise DataError(f"{key}: required text has no approved clip")

    unexpected = {path.name for path in audio_dir.iterdir()} - expected
    if unexpected:
        raise DataError(f"Unapproved files in {audio_dir}: {', '.join(sorted(unexpected))}")


# A longer wait is a spent daily limit: stop rather than sleep until the reset.
MAX_RETRY_WAIT_SECONDS = 600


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
            except (URLError, TimeoutError, ValueError, KeyError, IndexError) as error:
                if not retry_network_errors or attempt == RETRIES - 1:
                    raise on_network_error(error) from error
                print(f"Transcription retry: {type(error).__name__}", file=sys.stderr, flush=True)
        raise AssertionError("unreachable")
    except DailyLimitSpent:
        if extra_reserved and budget is not None:
            budget.refund(extra_standard_usd, tier="paid", count_request=False)
        raise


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


def _interaction_body(text: str, model: str, service_tier: ServiceTier) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [{"type": "speech_metadata", "style": LANGUAGE.style}],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": SETTINGS["voice"]}]},
    }
    if service_tier == "flex":
        body["service_tier"] = "flex"
    return body


def _extract_wav(result: dict[str, Any]) -> bytes:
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


def synthesize(
    text: str,
    key: str,
    model: str = DEFAULT_MODEL,
    *,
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
        make_body=lambda svc: _interaction_body(text, model, svc),
        parse_response=lambda data: data,
        on_http_error=lambda err: DataError(f"Gemini returned HTTP {err.code}"),
        on_429_exhausted=lambda err, _info: DataError(f"Gemini returned HTTP {err.code}"),
        on_network_error=lambda _err: DataError("Could not reach Gemini"),
    )
    return _extract_wav(result)


def has_inner_pause(text: str) -> bool:
    """A « … » blank, or a worked example (« Exemple : … »), has a pause the batch cut mistakes for a gap."""
    return "…" in text or "..." in text or text.startswith(LANGUAGE.worked_example)


def batches(texts: list[str], characters: int = BATCH_CHARACTERS) -> list[list[str]]:
    """Group texts up to BATCH_CHARACTERS; a text with an inner pause is always alone."""
    groups: list[list[str]] = []
    for text in texts:
        if (
            groups
            and not has_inner_pause(text)
            and not has_inner_pause(groups[-1][0])
            and sum(map(len, groups[-1])) + len(text) <= characters
        ):
            groups[-1].append(text)
        else:
            groups.append([text])
    return groups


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
        if tracker is not None and extra_std > 0:
            return synthesize(
                text,
                key,
                model,
                tier=tier,
                service_tier=effective_service,
                budget=tracker,
                extra_standard_usd=extra_std,
            )
        return synthesize(text, key, model, tier=tier, service_tier=effective_service)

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
    service_tier: ServiceTier = "standard",
    budget: BudgetTracker | None = None,
) -> list[tuple[bytes, str]]:
    """One call for the group; if it can't be cut cleanly, split it in halves (a pair goes alone).

    Returns each text's audio with the model that spoke it. Each call goes to Free tier first when
    configured, then falls back to Paid tier (and across `chain`) when a daily budget is spent.
    """
    keys = _normalize_keys(key)
    if len(group) == 1:
        for _attempt in range(2):
            audio, model = _synthesize_with_failover(
                group[0], keys, chain, service_tier, budget, texts_for_estimate=group
            )
            if not too_long(group[0], wav_seconds(audio)):
                return [(audio, model)]
            print(f"Too long for its text, once more: {group[0]!r}", file=sys.stderr, flush=True)
        raise DataError(f"Gemini read more than the text twice: {group[0]!r}")
    heard, model = _synthesize_with_failover(
        PAUSE.join(group), keys, chain, service_tier, budget, texts_for_estimate=group
    )
    try:
        pieces = split_speech(heard, group)
        if any(
            too_long(text, wav_seconds(piece)) for text, piece in zip(group, pieces, strict=True)
        ):
            raise DataError("A cut piece is too long for its text")
        print(f"One call for {len(group)} texts", file=sys.stderr, flush=True)
        return [(piece, model) for piece in pieces]
    except DataError as error:
        print(f"{error}: splitting {len(group)} texts", file=sys.stderr, flush=True)
        middle = 1 if len(group) == 2 else len(group) // 2
        return synthesize_group(
            group[:middle], keys, chain, service_tier=service_tier, budget=budget
        ) + synthesize_group(group[middle:], keys, chain, service_tier=service_tier, budget=budget)


def mp3_encoder() -> Any:
    """The encoder class: a fresh encoder per clip, since one keeps state until flushed."""
    try:
        import lameenc  # type: ignore[import-not-found]  # Only generation needs the encoder.
    except ImportError as error:
        raise DataError("Run generation with `uv run --with lameenc`") from error
    return lameenc.Encoder


def encode_mp3(encoder: Any, audio: bytes) -> bytes:
    try:
        with wave.open(io.BytesIO(audio)) as source:
            channels, width, rate = (
                source.getnchannels(),
                source.getsampwidth(),
                source.getframerate(),
            )
            frames = source.readframes(source.getnframes())
    except (EOFError, wave.Error) as error:
        raise DataError("Gemini did not return WAV audio") from error
    if width != 2:
        raise DataError("Expected 16-bit WAV audio from Gemini")
    encoder.set_bit_rate(int(SETTINGS["audiobitrate"]))
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return bytes(encoder.encode(frames) + encoder.flush())


def save_review(path: Path, review: dict[str, Any]) -> None:
    """Write workflow state whole or not at all."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def chain_for(model: str) -> tuple[str, ...]:
    if model == "auto":
        return TTS_CHAIN
    if model not in TTS_CHAIN:
        raise DataError(f"Unsupported speech model: {model}")
    return (model,)


def validate_request(texts: dict[str, str], output: Path) -> None:
    for key, text in texts.items():
        nonempty(text, key)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise DataError(f"{key!r}: invalid clip key")
        if LANGUAGE.voice_instruction.search(text):
            raise DataError(
                f"{key}: the text holds an instruction to the voice, which TTS would read aloud."
                " Send only the words the child hears."
            )
    if in_app_audio(output):
        raise DataError("Write the review clips outside the app's audio assets")


def generate(
    texts: dict[str, str],
    output: Path,
    model: str = "auto",
    characters: int = BATCH_CHARACTERS,
    *,
    service_tier: ServiceTier = DEFAULT_PAID_SERVICE_TIER,
    max_budget_usd: float | None = None,
) -> None:
    """Write <key>.mp3 for each text into a review folder and print what to approve.

    `model` is one speech model, or "auto" for TTS_CHAIN: each request goes to Free tier first
    (when configured), then falls back to Paid tier (using `service_tier`, default Flex 50% off).
    Paid requests require `max_budget_usd` or `GEMINI_MAX_BUDGET_USD` (pass `0` for Free-only).
    """
    validate_request(texts, output)
    budget = BudgetTracker(max_budget_usd)
    chain = chain_for(model)
    review: dict[str, Any] = {}
    review_path = output / "review.json"
    if output.exists():
        if not review_path.exists():
            raise DataError(f"{output}: choose a new review folder")
        earlier = read_json(review_path)
        review = {
            k: v
            for k, v in earlier.items()
            if k in texts and v["text"] == texts[k] and (output / f"{k}.mp3").exists()
        }
    keys = [k for k in texts if k not in review]
    groups = batches([texts[k] for k in keys], characters)
    credentials: list[tuple[Tier, str]] | None = None
    try:
        loaded = live_keys(chain)
        credentials = loaded
        tiers = [tier for tier, _key in loaded]
    except DataError:
        tiers = ["paid"]
    if groups and budget.max_budget_usd == 0.0:
        tiers = [t for t in tiers if t == "free"]
        if not tiers:
            budget.reserve(
                estimate_tts_usd(groups[0], chain[0], tier="paid", mode=service_tier),
                tier="paid",
                description=f"TTS {chain[0]} ({service_tier})",
            )
    elif groups and budget.max_budget_usd is None and "free" not in tiers:
        budget.reserve(
            estimate_tts_usd(groups[0], chain[0], tier="paid", mode=service_tier),
            tier="paid",
            description=f"TTS {chain[0]} ({service_tier})",
        )
    left = sum(remaining_today(m, tier=t) for t in tiers for m in chain)
    if len(groups) > left:
        raise LimitError(
            f"This run needs at least {len(groups)} requests and {left} are left today on "
            f"{', '.join(chain)}. Run `read_aloud.py plan` for the budget, or wait for the reset."
        )
    if credentials is None:
        credentials = live_keys(chain)
    encoder_factory = mp3_encoder()
    output.mkdir(parents=True, exist_ok=True)
    done = 0
    for group in groups:
        group_keys = keys[done : done + len(group)]
        produced = synthesize_group(
            group, credentials, chain, service_tier=service_tier, budget=budget
        )
        for clip_key, (piece, used) in zip(group_keys, produced, strict=True):
            mp3 = encode_mp3(encoder_factory(), piece)
            path = output / f"{clip_key}.mp3"
            path.write_bytes(mp3)
            review[clip_key] = {
                "text": texts[clip_key],
                "settings": {**settings(), "model": used},
                "sha256": audio_digest(mp3, path),
            }
            save_review(review_path, review)  # after each clip: a spent limit loses nothing
        done += len(group)
    if budget.free_requests or budget.paid_requests:
        print(
            f"Estimated Gemini spend: ${budget.spent_usd:.4f} "
            f"(free calls: {budget.free_requests}, paid calls: {budget.paid_requests})",
            file=sys.stderr,
            flush=True,
        )
    print(json.dumps(review, ensure_ascii=False, indent=2))


def speech_request(text: str) -> dict[str, Any]:
    """One Batch row: the bare text only.

    generateContent has no speech_metadata style annotation. Flash-Lite TTS reads a style line
    put before the text aloud (435 of 464 clips on 4 December 2026), and rejects a
    systemInstruction as an invalid argument, so the batch voice carries no style hint.
    """
    return {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": SETTINGS["voice"]}}
            },
        },
    }


def batch_submit(
    texts: dict[str, str],
    output: Path,
    model: str,
    *,
    max_budget_usd: float | None = None,
) -> None:
    validate_request(texts, output)
    if not texts:
        raise DataError("Provide at least one clip to generate")
    output.mkdir(parents=True, exist_ok=True)
    state_path = output / "batch.json"
    if state_path.exists():
        saved = read_json(state_path)
        raise DataError(
            f"{output}: existing batch {saved.get('job') or saved['display']}; use batch-collect"
        )
    if (output / "review.json").exists():
        raise DataError(f"{output}: choose a new folder for the batch review")

    lead_by_text: dict[str, str] = {}
    aliases = {key: lead_by_text.setdefault(text, key) for key, text in texts.items()}
    est = estimate_tts_usd(list(lead_by_text), model, tier="paid", mode="batch")
    budget = BudgetTracker(max_budget_usd)
    budget.reserve(est, tier="paid", description=f"TTS batch {model}")
    api = api_key("paid")
    display = f"appforkids-read-aloud-{uuid.uuid4().hex[:12]}"
    state: dict[str, Any] = {"display": display, "model": model, "texts": texts, "aliases": aliases}
    print(
        f"Submitting {len(lead_by_text)} distinct phrases for {len(texts)} clip keys as {display} "
        f"(est. ${est:.4f})",
        flush=True,
    )
    # Reserve the directory before paying for a job. Keep the display name if creating the job
    # loses its network response, so the operator can recover it without submitting twice.
    with state_path.open("x", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    try:
        source = gemini_batch.upload(
            api,
            display,
            ({"key": key, "request": speech_request(text)} for text, key in lead_by_text.items()),
        )
    except (OSError, DataError) as error:
        del error
        state_path.unlink()
        raise
    state["job"] = gemini_batch.submit(api, model, display, source)
    save_review(state_path, state)
    print(f"{state['job']} queued. Use batch-collect {output} to check or collect it.")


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


def batch_collect(output: Path, job: str | None = None) -> None:
    state_path = output / "batch.json"
    state = read_json(state_path)
    fields(state, {"display", "model", "texts", "aliases"}, {"job"}, "batch state")
    if in_app_audio(output):
        raise DataError("Write the review clips outside the app's audio assets")
    name = state.get("job") or job
    if not name or (job and job != name):
        raise DataError(f"Find the job named {state['display']} and pass its name with --job")
    api = api_key("paid")
    status = gemini_batch.status(api, name)
    if status.get("metadata", {}).get("displayName") != state["display"]:
        raise DataError(f"{name} does not match the saved Batch display name")
    if "job" not in state:
        state["job"] = name
        save_review(state_path, state)
    print(f"{name}: {status.get('metadata', {}).get('state', 'unknown')}", flush=True)
    if not status.get("done"):
        return
    if status.get("error"):
        raise DataError(f"{name}: {status['error'].get('message', 'batch failed')}")

    review_path = output / "review.json"
    review = read_json(review_path) if review_path.exists() else {}
    remaining: dict[str, list[str]] = {}
    for clip, source in state["aliases"].items():
        if clip not in review or not (output / f"{clip}.mp3").is_file():
            remaining.setdefault(source, []).append(clip)
    if not remaining:
        print(f"{len(review)} clips are ready for review.")
        return
    encoder = mp3_encoder()
    for row in gemini_batch.results(api, status):
        source = row.get("key")
        if source not in remaining or "error" in row:
            continue
        try:
            mp3 = encode_mp3(encoder(), batch_wav(row))
            sha = audio_digest(mp3, output / f"{source}.mp3")
            seconds = mp3_seconds(mp3, output / f"{source}.mp3")
            if too_long(state["texts"][source], seconds):
                raise DataError(f"{seconds:.1f} s is too long for its text; resubmit it")
        except (KeyError, StopIteration, ValueError, DataError) as error:
            print(f"{source}: {error or 'no audio returned'}", file=sys.stderr)
            continue
        for clip in remaining.pop(source):
            (output / f"{clip}.mp3").write_bytes(mp3)
            review[clip] = {
                "text": state["texts"][clip],
                "settings": {**BATCH_SETTINGS, "model": state["model"]},
                "sha256": sha,
            }
        save_review(review_path, review)
    print(f"{len(review)} clips are ready for review.")
    if remaining:
        failed = (clip for clips in remaining.values() for clip in clips)
        raise DataError(f"No usable Batch audio for: {', '.join(failed)}")


def plan(texts: dict[str, str], model: str, characters: int) -> None:
    """Print how many requests a generate run needs, remaining budgets, and estimated Paid USD."""
    chain = chain_for(model)
    groups = batches(list(texts.values()), characters)
    singles = sum(1 for group in groups if len(group) == 1)
    print(
        f"{len(texts)} clips, {sum(map(len, texts.values()))} characters, batches of up to {characters}"
    )
    print(f"At least {len(groups)} requests ({singles} alone: blanks and worked examples)")
    free_configured = optional_api_key("free") is not None
    if free_configured:
        for name in chain:
            print(f"{name} (free): {remaining_today(name, tier='free')} requests left today")
    else:
        print("Free tier: no free key configured (run scripts/setup-gemini-keys.sh to add one)")
    for name in chain:
        print(f"{name} (paid): {remaining_today(name, tier='paid')} requests left today")
    phrases = list(set(texts.values()))
    est_flex = estimate_tts_usd(list(texts.values()), chain[0], tier="paid", mode="flex")
    est_batch = estimate_tts_usd(phrases, chain[0], tier="paid", mode="batch")
    print(
        f"Estimated Paid cost on {chain[0]} (if Free exhausted): "
        f"Flex ${est_flex:.4f}, Batch ${est_batch:.4f}"
    )


TRANSCRIBE_MODEL = "gemini-3.5-flash-lite"
TRANSCRIBE_CHAIN = (TRANSCRIBE_MODEL, "gemini-3.8-flash")
TRANSCRIBE_GROUP = 8


def transcribe_chain_for(model: str) -> tuple[str, ...]:
    """Return the STT fallback ladder starting at `model` (cheapest first)."""
    if model in ("auto", TRANSCRIBE_MODEL):
        return TRANSCRIBE_CHAIN
    return (model,)


def transcribe_request(
    review: Path, keys: list[str], *, service_tier: ServiceTier = "standard"
) -> dict[str, Any]:
    """Build a GenerateContentRequest that transcribes up to TRANSCRIBE_GROUP clips in order."""
    parts: list[dict[str, Any]] = [{"text": LANGUAGE.transcribe_prompt}]
    for number, clip_key in enumerate(keys, 1):
        audio = base64.b64encode((review / f"{clip_key}.mp3").read_bytes()).decode()
        parts += [
            {"text": LANGUAGE.clip_heading.format(number=number)},
            {"inline_data": {"mime_type": "audio/mpeg", "data": audio}},
        ]
    body: dict[str, Any] = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "thinkingConfig": {"thinkingBudget": 0},
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
                "minItems": len(keys),
                "maxItems": len(keys),
            },
        },
    }
    if service_tier == "flex":
        body["serviceTier"] = "flex"
    return body


def _parse_transcript_response(result: dict[str, Any], count: int) -> list[str]:
    text = "".join(
        part.get("text", "")
        for part in result["candidates"][0]["content"]["parts"]
        if not part.get("thought")
    )
    heard = json.loads(text)
    if not isinstance(heard, list) or len(heard) != count:
        raise ValueError("a transcript count that differs from the clip count")
    return [str(item).strip() for item in heard]


def transcribe_group(
    review: Path,
    keys: list[str],
    model: str,
    api: str,
    *,
    tier: Tier = "paid",
    service_tier: ServiceTier = "standard",
    budget: BudgetTracker | None = None,
    extra_standard_usd: float = 0.0,
) -> list[str]:
    """Transcribe up to TRANSCRIBE_GROUP clips in one request; one transcript per clip, in order."""
    return _post_with_retry(
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        key=api,
        model=model,
        tier=tier,
        service_tier=service_tier,
        label="transcription",
        budget=budget,
        extra_standard_usd=extra_standard_usd,
        upgrade_description=f"STT {model} (standard fallback)",
        flex_timeout=600,
        standard_timeout=120,
        make_body=lambda svc: transcribe_request(review, keys, service_tier=svc),
        parse_response=lambda result: _parse_transcript_response(result, len(keys)),
        on_http_error=lambda err: DataError(f"{keys[0]}…: transcription failed ({err.code})"),
        on_429_exhausted=lambda _err, info: DataError(f"{keys[0]}…: {info.summary}"),
        on_network_error=lambda err: DataError(f"{keys[0]}…: transcription failed ({err})"),
        transient_http_codes=(500, 502, 503, 504),
        retry_network_errors=True,
    )


def _flag_transcripts(review: Path, expected: dict[str, Any], heard: dict[str, str]) -> list[str]:
    flagged = []
    for clip_key, entry in expected.items():
        same = LANGUAGE.comparable(heard[clip_key]) == LANGUAGE.comparable(entry["text"])
        clip = review / f"{clip_key}.mp3"
        # A transcript can leave out extra speech, such as a spoken style line (#137).
        seconds = mp3_seconds(clip.read_bytes(), clip)
        if too_long(entry["text"], seconds):
            flagged.append(clip_key)
            print(f"⏱ {clip_key}: {seconds:.1f} s is too long for {entry['text']!r}", flush=True)
        elif not same or LANGUAGE.problem_marker in heard[clip_key].upper():
            flagged.append(clip_key)
            print(f"≠ {clip_key}: {entry['text']!r} → {heard[clip_key]!r}", flush=True)
    print(f"{len(expected) - len(flagged)} of {len(expected)} clips match their text")
    return flagged


def transcribe(
    review: Path,
    model: str = TRANSCRIBE_MODEL,
    *,
    service_tier: ServiceTier = DEFAULT_PAID_SERVICE_TIER,
    max_budget_usd: float | None = None,
) -> list[str]:
    """Transcribe each reviewed clip with Gemini and flag any whose words or pace differ.

    A rough check for the parent, not a substitute for listening. Walks the cost-conservation
    ladder (Free 3.5 Flash-Lite -> Free 3.8 Flash -> Paid Flex 3.5 Flash-Lite -> Paid Flex
    3.8 Flash) when daily quotas are spent. Paid calls require `max_budget_usd` or
    `GEMINI_MAX_BUDGET_USD` (pass `0` for Free-only).
    """
    budget = BudgetTracker(max_budget_usd)
    chain = transcribe_chain_for(model)
    expected = read_json(review / "review.json")
    path = review / "transcripts.json"
    heard: dict[str, str] = read_json(path) if path.exists() else {}
    todo = [key for key in expected if key not in heard]
    credentials = live_keys(chain) if todo else []
    exhausted: set[tuple[Tier, str]] = set()
    for start in range(0, len(todo), TRANSCRIBE_GROUP):
        group = todo[start : start + TRANSCRIBE_GROUP]
        group_seconds = sum(
            mp3_seconds((review / f"{clip_key}.mp3").read_bytes(), review / f"{clip_key}.mp3")
            for clip_key in group
        )

        def _call_group(
            tier: Tier,
            key: str,
            picked_model: str,
            effective_service: ServiceTier,
            tracker: BudgetTracker | None,
            extra_std: float,
            *,
            _group: list[str] = group,
        ) -> list[str]:
            if extra_std > 0:
                return transcribe_group(
                    review,
                    _group,
                    picked_model,
                    key,
                    tier=tier,
                    service_tier=effective_service,
                    budget=tracker,
                    extra_standard_usd=extra_std,
                )
            return transcribe_group(
                review,
                _group,
                picked_model,
                key,
                tier=tier,
                service_tier=effective_service,
            )

        group_count = len(group)

        def _estimate_group(
            picked_model: str,
            tier: Tier,
            mode: Literal["standard", "flex", "batch"],
            *,
            _gs: float = group_seconds,
            _gl: int = group_count,
        ) -> float:
            return estimate_stt_usd(_gs, _gl, picked_model, tier=tier, mode=mode)

        result, _ = _run_on_ladder(
            chain,
            credentials,
            exhausted,
            service_tier,
            budget,
            estimate_fn=_estimate_group,
            label_prefix="STT",
            invoke=_call_group,
        )
        heard.update(zip(group, result, strict=True))
        save_review(path, heard)
        print(f"{len(heard)}/{len(expected)} transcribed", flush=True)
    if budget.free_requests or budget.paid_requests:
        print(
            f"Estimated STT spend: ${budget.spent_usd:.4f} "
            f"(free calls: {budget.free_requests}, paid calls: {budget.paid_requests})",
            file=sys.stderr,
            flush=True,
        )
    return _flag_transcripts(review, expected, heard)


def transcribe_batch_submit(
    review: Path,
    model: str = TRANSCRIBE_MODEL,
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Queue one Paid Batch API job (50% off Standard) to transcribe pending clips in `review`."""
    active_model = transcribe_chain_for(model)[0]
    expected = read_json(review / "review.json")
    state_path = review / "transcribe-batch.json"
    if state_path.exists():
        saved = read_json(state_path)
        raise DataError(
            f"{review}: existing transcription batch {saved.get('job') or saved['display']};"
            " use transcribe-batch-collect"
        )
    transcripts_path = review / "transcripts.json"
    heard: dict[str, str] = read_json(transcripts_path) if transcripts_path.exists() else {}
    todo = [key for key in expected if key not in heard]
    if not todo:
        print("All clips in this review folder are already transcribed.")
        return
    total_seconds = sum(
        mp3_seconds((review / f"{clip_key}.mp3").read_bytes(), review / f"{clip_key}.mp3")
        for clip_key in todo
    )
    est = estimate_stt_usd(total_seconds, len(todo), active_model, tier="paid", mode="batch")
    budget = BudgetTracker(max_budget_usd)
    budget.reserve(est, tier="paid", description=f"STT batch {active_model}")
    groups = {
        f"group-{index}": todo[start : start + TRANSCRIBE_GROUP]
        for index, start in enumerate(range(0, len(todo), TRANSCRIBE_GROUP))
    }
    api = api_key("paid")
    display = f"appforkids-transcribe-{uuid.uuid4().hex[:12]}"
    state: dict[str, Any] = {"display": display, "model": active_model, "groups": groups}
    print(
        f"Submitting {len(groups)} transcription batch row(s) for {len(todo)} clip(s) as "
        f"{display} (est. ${est:.4f})",
        flush=True,
    )
    with state_path.open("x", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    try:
        source = gemini_batch.upload(
            api,
            display,
            (
                {"key": row_key, "request": transcribe_request(review, clip_keys)}
                for row_key, clip_keys in groups.items()
            ),
        )
    except (OSError, DataError) as error:
        del error
        state_path.unlink()
        raise
    state["job"] = gemini_batch.submit(api, active_model, display, source)
    save_review(state_path, state)
    print(f"{state['job']} queued. Use transcribe-batch-collect {review} to check or collect it.")


def transcribe_batch_collect(review: Path, job: str | None = None) -> list[str]:
    """Check a queued transcription Batch job; once done, save transcripts.json and flag diffs."""
    state_path = review / "transcribe-batch.json"
    state = read_json(state_path)
    fields(state, {"display", "model", "groups"}, {"job"}, "transcribe batch state")
    if (
        not isinstance(state["display"], str)
        or not isinstance(state["model"], str)
        or not isinstance(state["groups"], dict)
    ):
        raise DataError(f"{state_path}: invalid transcription batch state types")
    name = state.get("job") or job
    if not name or (job and job != name):
        raise DataError(f"Find the job named {state['display']} and pass its name with --job")
    api = api_key("paid")
    status = gemini_batch.status(api, name)
    if status.get("metadata", {}).get("displayName") != state["display"]:
        raise DataError(f"{name} does not match the saved Batch display name")
    if "job" not in state:
        state["job"] = name
        save_review(state_path, state)
    print(f"{name}: {status.get('metadata', {}).get('state', 'unknown')}", flush=True)
    if not status.get("done"):
        return []
    if status.get("error"):
        raise DataError(f"{name}: {status['error'].get('message', 'batch failed')}")

    expected = read_json(review / "review.json")
    transcripts_path = review / "transcripts.json"
    heard: dict[str, str] = read_json(transcripts_path) if transcripts_path.exists() else {}
    groups: dict[str, list[str]] = state["groups"]
    missing = [key for key in groups if any(clip not in heard for clip in groups[key])]
    for row in gemini_batch.results(api, status):
        row_key = row.get("key")
        if row_key not in groups or "error" in row:
            continue
        clip_keys = groups[row_key]
        try:
            texts = _parse_transcript_response(row["response"], len(clip_keys))
        except (KeyError, IndexError, TypeError, ValueError) as error:
            print(f"{row_key}: {error}", file=sys.stderr)
            continue
        heard.update(zip(clip_keys, texts, strict=True))
        save_review(transcripts_path, heard)
        if row_key in missing:
            missing.remove(row_key)
    if missing:
        raise DataError(f"No usable Batch transcript for: {', '.join(missing)}")
    return _flag_transcripts(review, expected, heard)


RPM_HELP = (
    "requests per minute; default: 60%% of the stored limit for the model "
    "(GEMINI_LIMITS, read on LIMITS_READ_ON)"
)


def read_texts(path: Path) -> dict[str, str]:
    texts = read_json(path)
    if not isinstance(texts, dict) or not all(isinstance(text, str) for text in texts.values()):
        raise DataError(f"{path}: expected an object of clip key to text")
    return texts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validation = commands.add_parser("check")
    validation.add_argument("--app", default=default_app_id(), help="registered app ID")
    validation.add_argument("--audio-dir", type=Path, help="default: the app's own clips")
    generation = commands.add_parser(
        "generate", help="read a JSON object of clip key to exact text; write a review folder"
    )
    generation.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    generation.add_argument("output", type=Path, help="new folder outside the app's assets")
    generation.add_argument(
        "--model",
        choices=("auto", *TTS_CHAIN),
        default="auto",
        help="auto: the cheapest model with requests left today, then the next",
    )
    generation.add_argument("--rpm", type=float, help=RPM_HELP)
    generation.add_argument("--batch-characters", type=int, default=BATCH_CHARACTERS)
    generation.add_argument(
        "--service-tier",
        choices=SERVICE_TIERS,
        default=DEFAULT_PAID_SERVICE_TIER,
        help="paid-tier service tier after Free tier is exhausted (default: flex, 50%% off)",
    )
    budget_help = (
        "max Paid USD spend for this job (or GEMINI_MAX_BUDGET_USD; 0 allows Free tier only)"
    )
    generation.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    planning = commands.add_parser("plan", help="count the requests a generate run needs")
    planning.add_argument("texts", type=Path)
    planning.add_argument("--model", choices=("auto", *TTS_CHAIN), default="auto")
    planning.add_argument("--batch-characters", type=int, default=BATCH_CHARACTERS)
    transcription = commands.add_parser(
        "transcribe", help="transcribe a review folder's clips and flag the ones that differ"
    )
    transcription.add_argument("review", type=Path, help="a folder written by generate")
    transcription.add_argument(
        "--model",
        default="auto",
        help="auto (3.5-flash-lite then 3.8-flash) or a specific Gemini audio model",
    )
    transcription.add_argument("--rpm", type=float, help=RPM_HELP)
    transcription.add_argument(
        "--service-tier",
        choices=SERVICE_TIERS,
        default=DEFAULT_PAID_SERVICE_TIER,
        help="paid-tier service tier after Free tier is exhausted (default: flex, 50%% off)",
    )
    transcription.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    transcribe_sub = commands.add_parser(
        "transcribe-batch-submit",
        help="queue one Paid Batch job (50%% off Standard) to transcribe a review folder",
    )
    transcribe_sub.add_argument("review", type=Path, help="a folder written by generate")
    transcribe_sub.add_argument("--model", default=TRANSCRIBE_MODEL, help="a Gemini audio model")
    transcribe_sub.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    transcribe_col = commands.add_parser(
        "transcribe-batch-collect",
        help="check a queued transcription Batch job and flag mismatched clips",
    )
    transcribe_col.add_argument("review", type=Path, help="the folder given to submit")
    transcribe_col.add_argument("--job", help="batches/… name, if submit lost the response")
    submission = commands.add_parser(
        "batch-submit",
        help="queue one Gemini Batch job, one request per distinct text, half the live price",
    )
    submission.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    submission.add_argument("output", type=Path, help="new folder outside the app's assets")
    submission.add_argument("--model", choices=TTS_CHAIN, default=TTS_CHAIN[0])
    submission.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    collection = commands.add_parser(
        "batch-collect", help="check a queued Batch job; once done, write its clips for review"
    )
    collection.add_argument("output", type=Path, help="the folder given to batch-submit")
    collection.add_argument("--job", help="batches/… name, if batch-submit lost the response")
    for command in (
        generation,
        planning,
        transcription,
        transcribe_sub,
        transcribe_col,
        submission,
        collection,
    ):
        command.add_argument(
            "--app", default=default_app_id(), help="registered app ID; sets the speech language"
        )
    args = parser.parse_args()
    try:
        use_language(languages.speech_for_app(args.app))
        if args.command == "check":
            check(args.audio_dir or audio_dir(args.app))
        elif args.command == "batch-collect":
            batch_collect(args.output, args.job)
        elif args.command == "batch-submit":
            batch_submit(
                read_texts(args.texts),
                args.output,
                args.model,
                max_budget_usd=args.max_budget_usd,
            )
        elif args.command == "transcribe-batch-submit":
            transcribe_batch_submit(args.review, args.model, max_budget_usd=args.max_budget_usd)
        elif args.command == "transcribe-batch-collect":
            flagged = transcribe_batch_collect(args.review, args.job)
            if flagged:
                print(f"Regenerate or review: {', '.join(flagged)}", file=sys.stderr)
                return 1
        elif args.command == "transcribe":
            if args.rpm is not None:
                set_rpm(args.rpm)
            flagged = transcribe(
                args.review,
                args.model,
                service_tier=args.service_tier,
                max_budget_usd=args.max_budget_usd,
            )
            if flagged:
                print(f"Regenerate or review: {', '.join(flagged)}", file=sys.stderr)
                return 1
        else:
            texts = read_texts(args.texts)
            if args.command == "plan":
                plan(texts, args.model, args.batch_characters)
            else:
                if args.rpm is not None:
                    set_rpm(args.rpm)
                generate(
                    texts,
                    args.output,
                    args.model,
                    args.batch_characters,
                    service_tier=args.service_tier,
                    max_budget_usd=args.max_budget_usd,
                )
    except (OSError, DataError, LimitError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
