#!/usr/bin/env python3
"""Generate read-aloud clips for review, run spoken-language checks, and validate APK audio."""

import argparse
import datetime
import functools
import io
import json
import re
import sys
import wave
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import gemini_batch
import gemini_speech
import languages
from app_registry import default_app_id, registry
from audio_clip import audio_digest, mp3_seconds, too_long
from audio_clip import split_speech as split_speech
from gemini_credentials import Tier, api_key, optional_api_key
from gemini_limits import (
    BudgetTracker,
    LimitError,
    estimate_stt_usd,
    estimate_tts_usd,
    remaining_today,
)
from gemini_speech import (
    DEFAULT_PAID_SERVICE_TIER,
    LANGUAGE_CHECK_MODEL,
    SERVICE_TIERS,
    TRANSCRIBE_MODEL,
    GeminiEngine,
    ServiceTier,
    batch_wav,
    chain_for,
    live_keys,
    set_rpm,
    transcribe_chain_for,
)
from heard_clips import FILE_NAME, LANGUAGE_CHECK, TRANSCRIBE, HeardClips
from jsonio import DataError, fields, nonempty, read_json
from language_packs import (
    DIGIT,
    SPOKEN_WORDS_CHECK,
    language_code,
    needs_number_check,
    normalized_words,
    unheard_sentence,
)
from languages import SpeechLanguage
from speech_engine import Heard, NoVerdict, SpeechEngine, available_engines, get_engine
from word_endings import ENDING, spell_endings, unspelled_ending

REPO = Path(__file__).resolve().parents[1]


def audio_dir(app_id: str | None = None) -> Path:
    """An app's approved clips: app/src/<flavor>/assets/audio."""
    return registry().app(app_id or default_app_id()).assets / "audio"


def heard_clips(app_id: str) -> HeardClips:
    """An app's saved speech-to-text answers: app/src/<flavor>/heard-clips.json."""
    return HeardClips(registry().app(app_id).folder / FILE_NAME)


def in_app_audio(path: Path) -> bool:
    """Whether path is inside any app's approved clips, which only review may change."""
    return any(path.resolve().is_relative_to(audio_dir(app.id)) for app in registry().apps)


def _default_language() -> SpeechLanguage:
    return languages.speech_for_app(default_app_id())


_DEFAULT_ENGINE = GeminiEngine()


def _require_gemini_engine(engine: SpeechEngine | None, command: str) -> GeminiEngine:
    active_engine = engine or _DEFAULT_ENGINE
    if not isinstance(active_engine, GeminiEngine):
        raise DataError(
            f"{command} supports only the 'gemini' speech engine (got {active_engine.name!r})"
        )
    return active_engine


def _validate_batch_language(
    state: dict[str, Any], active_language: SpeechLanguage, state_path: Path
) -> None:
    saved_lang = state.get("language")
    if saved_lang is not None:
        nonempty(saved_lang, f"{state_path} language")
        if saved_lang != active_language.speech_code:
            raise DataError(
                f"{state_path}: saved batch language {saved_lang!r} does not match "
                f"app language {active_language.speech_code!r}"
            )


def _load_review_entries(path: Path) -> dict[str, dict[str, Any]]:
    data = read_json(path)
    if not isinstance(data, dict):
        raise DataError(f"{path}: expected an object of clip key to entry")
    for clip_key, entry in data.items():
        if not isinstance(clip_key, str) or not clip_key:
            raise DataError(f"{path}: expected non-empty clip key")
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("text"), str)
            or not entry["text"].strip()
        ):
            raise DataError(f"{path}: {clip_key}: entry must include non-empty text")
    return data


def _load_transcripts_map(path: Path) -> dict[str, dict[str, str]]:
    """Read clip key -> {"text", "sha256"}; a bare string (old format) has no hash, so is stale."""
    data = read_json(path)
    if not isinstance(data, dict):
        raise DataError(f"{path}: expected an object of clip key to transcript")
    records: dict[str, dict[str, str]] = {}
    for key, value in data.items():
        if isinstance(value, str):
            value = {"text": value}
        if (
            not isinstance(key, str)
            or not key
            or not isinstance(value, dict)
            or not isinstance(value.get("text"), str)
            or not isinstance(value.get("sha256", ""), str)
        ):
            raise DataError(f"{path}: expected an object of clip key to transcript")
        records[key] = value
    return records


def _clip_digest(review: Path, clip_key: str) -> str:
    clip = review / f"{clip_key}.mp3"
    return audio_digest(clip.read_bytes(), clip)


def _saved_hearings(
    folder: Path, keys: Iterable[str], *sources: Mapping[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """For each clip, the first source's record that heard exactly the recording in `folder`."""
    saved: dict[str, dict[str, Any]] = {}
    for key in keys:
        # A missing clip has no saved hearing; hearing it then reports the missing file.
        if not any(key in source for source in sources) or not (folder / f"{key}.mp3").exists():
            continue
        digest = _clip_digest(folder, key)
        for source in sources:
            if key in source and source[key].get("sha256") == digest:
                saved[key] = source[key]
                break
    return saved


def _now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


def _load_language_check_results(path: Path) -> dict[str, dict[str, Any]]:
    data = read_json(path)
    if not isinstance(data, dict):
        raise DataError(f"{path}: expected an object of clip key to languageCheck record")
    for clip_key, record in data.items():
        if not isinstance(clip_key, str) or not clip_key or not isinstance(record, dict):
            raise DataError(f"{path}: {clip_key!r}: language-check result must be an object")
        fields(
            record,
            {"transcript", "language", "engine", "model", "date"},
            {"check", "numbers", "sha256"},
            f"{path} {clip_key}",
        )
        if "check" in record and record["check"] != SPOKEN_WORDS_CHECK:
            raise DataError(f"{path}: {clip_key} check must be {SPOKEN_WORDS_CHECK!r}")
        if "numbers" in record and not (
            isinstance(record["numbers"], list)
            and all(
                isinstance(item, dict)
                and isinstance(item.get("spoken"), str)
                and isinstance(item.get("language"), str)
                for item in record["numbers"]
            )
        ):
            raise DataError(f"{path}: {clip_key} numbers must be a list of {{spoken, language}}")
        for field_name in ("transcript", "language"):
            if not isinstance(record[field_name], str):
                raise DataError(f"{path}: {clip_key} {field_name} must be a string")
        for field_name in ("engine", "model", "date"):
            nonempty(record[field_name], f"{path} {clip_key}.{field_name}")
    return data


def settings(
    language: SpeechLanguage | None = None,
    *,
    engine: SpeechEngine | None = None,
    model: str | None = None,
) -> dict[str, str]:
    """The live voice settings for a language and speech engine."""
    active_engine = engine or _DEFAULT_ENGINE
    return active_engine.live_settings(language or _default_language(), model)


def batch_settings(
    language: SpeechLanguage | None = None,
    *,
    engine: SpeechEngine | None = None,
    model: str | None = None,
) -> dict[str, str]:
    """The batch voice settings for a language and speech engine."""
    active_engine = engine or _DEFAULT_ENGINE
    return active_engine.batch_settings(language or _default_language(), model)


def voice_settings(
    language: SpeechLanguage, *, engine: SpeechEngine | None = None
) -> list[dict[str, str]]:
    """Every settings record an approved clip in this language may carry."""
    return (engine or _DEFAULT_ENGINE).accepted_settings(language)


BATCH_CHARACTERS = 600


def _accepted_settings_for_clip(
    clip_settings: Any, language: SpeechLanguage
) -> list[dict[str, str]]:
    if isinstance(clip_settings, dict) and isinstance(clip_settings.get("engine"), str):
        return get_engine(clip_settings["engine"]).accepted_settings(language)
    return voice_settings(language)


def _check_clip(
    key: str,
    clip: dict[str, Any],
    path: Path,
    language: SpeechLanguage,
    *,
    require_language_check: bool = True,
) -> None:
    """Whether the recording at `path` may ship under this manifest entry."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
        raise DataError(f"{key!r}: invalid clip key")
    fields(clip, {"text", "settings", "approval"}, set(), key)
    nonempty(clip["text"], key)
    if clip["settings"] not in _accepted_settings_for_clip(clip["settings"], language):
        raise DataError(f"{key}: unsupported voice settings")
    approval = clip["approval"]
    required_approval = {"text", "settings", "by", "date", "sha256"}
    optional_approval = set() if require_language_check else {"languageCheck"}
    if require_language_check:
        required_approval.add("languageCheck")
    fields(approval, required_approval, optional_approval, key)
    nonempty(approval["by"], key)
    nonempty(approval["date"], key)
    try:
        date = datetime.date.fromisoformat(approval["date"])
    except ValueError as error:
        raise DataError(f"{key}: expected an approval date in YYYY-MM-DD form") from error
    if date.isoformat() != approval["date"]:
        raise DataError(f"{key}: expected an approval date in YYYY-MM-DD form")
    if "languageCheck" in approval:
        _validate_language_check_record(
            key, clip["text"], clip["settings"], approval["languageCheck"], language
        )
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


def check(
    audio_dir: Path,
    language: SpeechLanguage | None = None,
    *,
    require_language_check: bool = True,
) -> None:
    active_language = language or _default_language()
    manifest = read_json(audio_dir / "manifest.json")
    fields(manifest, {"required", "clips"}, set(), "audio manifest")
    required, clips = manifest["required"], manifest["clips"]
    if not isinstance(required, dict) or not isinstance(clips, dict):
        raise DataError("audio manifest: required and clips must be objects")

    expected = {"manifest.json"}
    for key, clip in clips.items():
        expected.add(f"{key}.mp3")
        _check_clip(
            key,
            clip,
            audio_dir / f"{key}.mp3",
            active_language,
            require_language_check=require_language_check,
        )

    if require_language_check and in_app_audio(audio_dir):
        _check_saved_hearings(audio_dir, clips)

    for key, text in required.items():
        nonempty(text, key)
        if key not in clips or clips[key]["text"] != text:
            raise DataError(f"{key}: required text has no approved clip")

    unexpected = {path.name for path in audio_dir.iterdir()} - expected
    if unexpected:
        raise DataError(f"Unapproved files in {audio_dir}: {', '.join(sorted(unexpected))}")


def _check_saved_hearings(audio_dir: Path, clips: dict[str, dict[str, Any]]) -> None:
    """Each bundled recording needs its speech-to-text answer saved, so it is never paid for again."""
    store = HeardClips(audio_dir.parents[1] / FILE_NAME)
    saved = store.load(LANGUAGE_CHECK)
    missing = [
        key
        for key, clip in clips.items()
        if saved.get(key, {}).get("sha256") != clip["approval"]["sha256"]
    ]
    if missing:
        raise DataError(
            f"{store.path}: no saved hearing of {', '.join(sorted(missing)[:10])}"
            f" ({len(missing)} clips); run language-check on them and commit the file"
        )


AMBIGUOUS_SHORT_WORD = "ambiguous-short-word"


def _validate_language_check_record(
    key: str,
    clip_text: str,
    clip_settings: Any,
    record: Any,
    language: SpeechLanguage,
) -> None:
    if not isinstance(record, dict):
        raise DataError(f"{key}: languageCheck must be an object")
    fields(
        record,
        {"engine", "model", "heard", "date"},
        {"status", "note", "check"},
        f"{key} languageCheck",
    )
    for field_name in ("engine", "model", "heard", "date"):
        nonempty(record[field_name], f"{key} languageCheck.{field_name}")
    try:
        date = datetime.date.fromisoformat(record["date"])
    except ValueError as error:
        raise DataError(f"{key}: expected languageCheck date in YYYY-MM-DD form") from error
    if date.isoformat() != record["date"]:
        raise DataError(f"{key}: expected languageCheck date in YYYY-MM-DD form")
    if "check" in record and record["check"] != SPOKEN_WORDS_CHECK:
        raise DataError(f"{key}: languageCheck.check must be {SPOKEN_WORDS_CHECK!r}")
    status = record.get("status")
    if status is None:
        detected = str(record["heard"]).split("-")[0].casefold()
        if detected != language.primary_language:
            raise DataError(
                f"{key}: languageCheck heard {record['heard']!r}, expected {language.primary_language!r}"
            )
        if needs_number_check(clip_text) and record.get("check") != SPOKEN_WORDS_CHECK:
            raise DataError(
                f"{key}: text has a digit or maths symbol, so its languageCheck must come from the "
                f"spoken-words check (check: {SPOKEN_WORDS_CHECK!r}); run language-check "
                "--needs-number-check"
            )
        return
    if status != AMBIGUOUS_SHORT_WORD:
        raise DataError(f"{key}: unsupported languageCheck status {status!r}")
    if not isinstance(record.get("note"), str) or not record["note"].strip():
        raise DataError(f"{key}: {AMBIGUOUS_SHORT_WORD} requires a non-empty note")
    words = normalized_words(clip_text)
    if len(words) > 2:
        raise DataError(f"{key}: {AMBIGUOUS_SHORT_WORD} applies only to 1-2 word clips")
    if not isinstance(clip_settings, dict) or clip_settings.get("language") != language.speech_code:
        raise DataError(
            f"{key}: {AMBIGUOUS_SHORT_WORD} requires settings.language == {language.speech_code!r}"
        )


def has_inner_pause(text: str, language: SpeechLanguage | None = None) -> bool:
    """Whether a text has a pause of its own that the batch cut can mistake for the gap to the next.

    True for a « … » blank, a worked example (« Exemple : … ») and a text of several sentences. The
    cut takes the longest pauses, so a pause between two sentences gave a clip half its text and
    shifted the clips after it (#285).
    """
    lang = language or _default_language()
    return (
        "…" in text
        or "..." in text
        or text.startswith(lang.worked_example)
        or re.search(r"[.?!]\s+\S", text) is not None
    )


def must_send_alone(text: str, language: SpeechLanguage | None = None) -> bool:
    """Keep texts with a pause or a spelled ending, and short risky words, in their own request."""
    lang = language or _default_language()
    if has_inner_pause(text, lang) or ENDING.search(text):
        return True
    words = normalized_words(text)
    return len(words) <= 2 and any(word in lang.risky_alone for word in words)


def batches(
    texts: list[str], characters: int = BATCH_CHARACTERS, language: SpeechLanguage | None = None
) -> list[list[str]]:
    """Group texts up to `characters`; inner-pause and short risky texts always go alone."""
    lang = language or _default_language()
    groups: list[list[str]] = []
    for text in texts:
        if (
            groups
            and not must_send_alone(text, lang)
            and not must_send_alone(groups[-1][0], lang)
            and sum(map(len, groups[-1])) + len(text) <= characters
        ):
            groups[-1].append(text)
        else:
            groups.append([text])
    return groups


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
        raise DataError("Speech engine did not return WAV audio") from error
    if width != 2:
        raise DataError("Expected 16-bit WAV audio from speech engine")
    encoder.set_bit_rate(int(gemini_speech.AUDIO_BITRATE))
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return bytes(encoder.encode(frames) + encoder.flush())


def save_review(path: Path, review: dict[str, Any]) -> None:
    """Write workflow state whole or not at all."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def validate_request(
    texts: dict[str, str], output: Path, language: SpeechLanguage | None = None
) -> None:
    lang = language or _default_language()
    for key, text in texts.items():
        nonempty(text, key)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise DataError(f"{key!r}: invalid clip key")
        if lang.voice_instruction.search(text):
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
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
    use_carrier: bool = False,
) -> None:
    """Write `<key>.mp3` for each text into a review folder and print what to approve."""
    active_language = language or _default_language()
    active_engine = engine or _DEFAULT_ENGINE
    validate_request(texts, output, active_language)
    review: dict[str, Any] = {}
    review_path = output / "review.json"
    if output.exists():
        if not review_path.exists():
            raise DataError(f"{output}: choose a new review folder")
        earlier = _load_review_entries(review_path)
        review = {
            k: v
            for k, v in earlier.items()
            if k in texts and v["text"] == texts[k] and (output / f"{k}.mp3").exists()
        }
    keys = [k for k in texts if k not in review]
    if use_carrier:
        groups = [[texts[k]] for k in keys]
    else:
        groups = batches([texts[k] for k in keys], characters, active_language)

    budget: BudgetTracker | None = None
    credentials: list[tuple[Tier, str]] | None = None
    if isinstance(active_engine, GeminiEngine):
        budget = BudgetTracker(max_budget_usd)
        chain = chain_for(model)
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
        spoken = [active_language.spoken_text(spell_endings(text)) for text in group]
        request_group = [active_language.carrier_prefix, spoken[0]] if use_carrier else spoken
        if isinstance(active_engine, GeminiEngine):
            produced = active_engine.synthesize_group(
                request_group,
                active_language,
                model,
                service_tier=service_tier,
                budget=budget,
                keys=credentials,
                allow_split=not use_carrier,
            )
        else:
            produced = active_engine.synthesize_group(
                request_group,
                active_language,
                model,
                max_budget_usd=max_budget_usd,
                service_tier=service_tier,
            )
        if use_carrier:
            produced = [produced[1]]
        for clip_key, (piece, used) in zip(group_keys, produced, strict=True):
            mp3 = encode_mp3(encoder_factory(), piece)
            path = output / f"{clip_key}.mp3"
            path.write_bytes(mp3)
            review[clip_key] = {
                "text": texts[clip_key],
                "settings": active_engine.live_settings(active_language, used),
                "sha256": audio_digest(mp3, path),
            }
            save_review(review_path, review)  # after each clip: a spent limit loses nothing
        done += len(group)
    if budget is not None and (budget.free_requests or budget.paid_requests):
        print(
            f"Estimated Gemini spend: ${budget.spent_usd:.4f} "
            f"(free calls: {budget.free_requests}, paid calls: {budget.paid_requests})",
            file=sys.stderr,
            flush=True,
        )
    print(json.dumps(review, ensure_ascii=False, indent=2))


def batch_submit(
    texts: dict[str, str],
    output: Path,
    model: str,
    *,
    max_budget_usd: float | None = None,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
) -> None:
    _require_gemini_engine(engine, "batch-submit")
    active_language = language or _default_language()
    validate_request(texts, output, active_language)
    if not texts:
        raise DataError("Provide at least one clip to generate")
    mp3_encoder()  # batch-collect needs it: say so before paying for the job.
    output.mkdir(parents=True, exist_ok=True)
    state_path = output / "batch.json"
    gemini_batch.ensure_no_pending_job(state_path, "use batch-collect")
    if (output / "review.json").exists():
        raise DataError(f"{output}: choose a new folder for the batch review")

    lead_by_text: dict[str, str] = {}
    aliases = {key: lead_by_text.setdefault(text, key) for key, text in texts.items()}
    est = estimate_tts_usd(list(lead_by_text), model, tier="paid", mode="batch")
    budget = BudgetTracker(max_budget_usd)
    budget.reserve(est, tier="paid", description=f"TTS batch {model}")
    api = api_key("paid")
    state = gemini_batch.submit_job(
        state_path,
        key=api,
        model=model,
        display_prefix="appforkids-read-aloud",
        rows=(
            {
                "key": key,
                "request": gemini_speech.speech_request(
                    active_language.spoken_text(spell_endings(text)), active_language
                ),
            }
            for text, key in lead_by_text.items()
        ),
        metadata={
            "language": active_language.speech_code,
            "texts": texts,
            "aliases": aliases,
        },
        collect_hint="use batch-collect",
        summary=(
            f"Submitting {len(lead_by_text)} distinct phrases for {len(texts)} clip keys "
            f"as {{display}} (est. ${est:.4f})"
        ),
    )
    print(f"{state['job']} queued. Use batch-collect {output} to check or collect it.")


def batch_collect(
    output: Path,
    job: str | None = None,
    *,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
) -> None:
    _require_gemini_engine(engine, "batch-collect")
    active_language = language or _default_language()
    state_path = output / "batch.json"

    def _validate(state: dict[str, Any]) -> None:
        if (
            not isinstance(state["texts"], dict)
            or any(
                not isinstance(k, str) or not isinstance(v, str) for k, v in state["texts"].items()
            )
            or not isinstance(state["aliases"], dict)
            or any(
                not isinstance(k, str) or not isinstance(v, str)
                for k, v in state["aliases"].items()
            )
        ):
            raise DataError(f"{state_path}: invalid batch state types")
        _validate_batch_language(state, active_language, state_path)
        if in_app_audio(output):
            raise DataError("Write the review clips outside the app's audio assets")

    collected = gemini_batch.collect_job(
        state_path,
        key=lambda: api_key("paid"),
        required_fields={"texts", "aliases"},
        optional_fields={"language"},
        label="batch state",
        job=job,
        validate=_validate,
    )
    if collected is None:
        return
    state = collected.state

    review_path = output / "review.json"
    review = _load_review_entries(review_path) if review_path.exists() else {}
    remaining: dict[str, list[str]] = {}
    for clip, source in state["aliases"].items():
        if clip not in review or not (output / f"{clip}.mp3").is_file():
            remaining.setdefault(source, []).append(clip)
    if not remaining:
        print(f"{len(review)} clips are ready for review.")
        return
    encoder = mp3_encoder()
    clip_settings = batch_settings(active_language, model=state["model"])
    for row in collected.rows:
        source = row.get("key")
        if source not in remaining:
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
                "settings": clip_settings,
                "sha256": sha,
            }
        save_review(review_path, review)
    print(f"{len(review)} clips are ready for review.")
    if remaining:
        failed = (clip for clips in remaining.values() for clip in clips)
        raise DataError(f"No usable Batch audio for: {', '.join(failed)}")


def plan(
    texts: dict[str, str],
    model: str,
    characters: int,
    *,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
) -> None:
    """Print how many requests a generate run needs, remaining budgets, and estimated Paid USD."""
    _require_gemini_engine(engine, "plan")
    active_language = language or _default_language()
    chain = chain_for(model)
    groups = batches(list(texts.values()), characters, active_language)
    singles = sum(1 for group in groups if len(group) == 1)
    print(
        f"{len(texts)} clips, {sum(map(len, texts.values()))} characters, batches of up to {characters}"
    )
    print(f"At least {len(groups)} requests ({singles} alone: blanks, examples, and risky words)")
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


def _flag_transcripts(
    review: Path,
    expected: dict[str, Any],
    heard: dict[str, str],
    language: SpeechLanguage | None = None,
) -> list[str]:
    lang = language or _default_language()
    flagged = []
    for clip_key, entry in expected.items():
        same = lang.comparable(heard[clip_key]) == lang.comparable(entry["text"])
        homophone = lang.homophone_match(entry["text"], heard[clip_key])
        clip = review / f"{clip_key}.mp3"
        seconds = mp3_seconds(clip.read_bytes(), clip)
        if too_long(entry["text"], seconds):
            flagged.append(clip_key)
            print(f"⏱ {clip_key}: {seconds:.1f} s is too long for {entry['text']!r}", flush=True)
        elif lang.problem_marker in heard[clip_key].upper() or (not same and homophone is None):
            flagged.append(clip_key)
            print(f"≠ {clip_key}: {entry['text']!r} → {heard[clip_key]!r}", flush=True)
        elif homophone is not None:
            print(
                f"≈ {clip_key}: {entry['text']!r} heard {heard[clip_key]!r}"
                f" (homophone {homophone[0]!r}/{homophone[1]!r})",
                flush=True,
            )
    print(f"{len(expected) - len(flagged)} of {len(expected)} clips match their text")
    return flagged


def _saved_transcripts(
    review: Path, keys: Iterable[str], heard_store: HeardClips | None
) -> dict[str, dict[str, Any]]:
    path = review / "transcripts.json"
    local = _load_transcripts_map(path) if path.exists() else {}
    # The folder's own answer first: the store keeps only the latest one per clip key.
    return _saved_hearings(review, keys, local, heard_store.load(TRANSCRIBE) if heard_store else {})


def _heard_other_words(text: str, heard: str, language: SpeechLanguage) -> bool:
    return (
        language.comparable(heard) != language.comparable(text)
        and language.homophone_match(text, heard) is None
    )


def _misheard_in_company(
    records: Mapping[str, dict[str, Any]],
    expected: Mapping[str, dict[str, Any]],
    language: SpeechLanguage,
) -> list[str]:
    """Clips that differ in an answer shared with other clips: its rows can shift (#285)."""
    return [
        key
        for key in expected
        if key in records
        and records[key].get("alone") != "yes"
        and _heard_other_words(expected[key]["text"], records[key]["text"], language)
    ]


def transcribe(
    review: Path,
    model: str = TRANSCRIBE_MODEL,
    *,
    service_tier: ServiceTier = DEFAULT_PAID_SERVICE_TIER,
    max_budget_usd: float | None = None,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
    heard_store: HeardClips | None = None,
) -> list[str]:
    """Transcribe each reviewed clip in `language` and flag any whose words or pace differ.

    A request with several clips can shift its rows, giving good clips their neighbours' words, so
    a clip that differs is heard once more alone before it is flagged (#285).
    """
    active_language = language or _default_language()
    active_engine = engine or _DEFAULT_ENGINE
    is_gemini = isinstance(active_engine, GeminiEngine)
    active_model = transcribe_chain_for(model)[0] if is_gemini else model
    expected = _load_review_entries(review / "review.json")
    path = review / "transcripts.json"
    records = _saved_transcripts(review, expected, heard_store)
    heard = {key: record["text"] for key, record in records.items()}
    todo = [key for key in expected if key not in heard]

    budget: BudgetTracker | None = None
    credentials: list[tuple[Tier, str]] | None = None
    exhausted: set[tuple[Tier, str]] = set()

    if (todo or _misheard_in_company(records, expected, active_language)) and isinstance(
        active_engine, GeminiEngine
    ):
        budget = BudgetTracker(max_budget_usd)
        chain = transcribe_chain_for(model)
        credentials = live_keys(chain)

    group_size = gemini_speech.batch_group_size(model)

    def hear(group: list[str]) -> None:
        clips = [review / f"{clip_key}.mp3" for clip_key in group]
        digests = [_clip_digest(review, clip_key) for clip_key in group]
        if isinstance(active_engine, GeminiEngine):
            results = active_engine.transcribe_group(
                clips,
                active_language,
                model,
                service_tier=service_tier,
                budget=budget,
                keys=credentials,
                exhausted=exhausted,
            )
        else:
            results = active_engine.transcribe_group(
                clips,
                active_language,
                model,
                max_budget_usd=max_budget_usd,
                service_tier=service_tier,
            )
        for clip_key, digest, item in zip(group, digests, results, strict=True):
            heard[clip_key] = item.text
            records[clip_key] = {
                "text": item.text,
                "sha256": digest,
                "model": active_model,
                "date": _now(),
            }
            if len(group) == 1:
                records[clip_key]["alone"] = "yes"
        save_review(path, records)
        if heard_store is not None:
            heard_store.save(TRANSCRIBE, {clip_key: records[clip_key] for clip_key in group})
        print(f"{len(heard)}/{len(expected)} transcribed", flush=True)

    for start in range(0, len(todo), group_size):
        hear(todo[start : start + group_size])
    shared = _misheard_in_company(records, expected, active_language)
    if shared:
        print(f"Hearing {len(shared)} differing clip(s) again, one by one", flush=True)
    for clip_key in shared:
        hear([clip_key])
    if budget is not None and (budget.free_requests or budget.paid_requests):
        print(
            f"Estimated STT spend: ${budget.spent_usd:.4f} "
            f"(free calls: {budget.free_requests}, paid calls: {budget.paid_requests})",
            file=sys.stderr,
            flush=True,
        )
    return _flag_transcripts(review, expected, heard, active_language)


def transcribe_batch_submit(
    review: Path,
    model: str = TRANSCRIBE_MODEL,
    *,
    max_budget_usd: float | None = None,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
    heard_store: HeardClips | None = None,
) -> None:
    """Queue one Paid Batch API job (50% off Standard) to transcribe pending clips in `review`.

    Each clip gets a row of its own, so no answer can shift to its neighbour. A Batch row costs no
    waiting, and hearing 1,000 clips this way stays under 0.10 USD.
    """
    _require_gemini_engine(engine, "transcribe-batch-submit")
    active_language = language or _default_language()
    active_model = transcribe_chain_for(model)[0]
    expected = _load_review_entries(review / "review.json")
    state_path = review / "transcribe-batch.json"
    gemini_batch.ensure_no_pending_job(
        state_path, "use transcribe-batch-collect", label="transcription batch"
    )
    records = _saved_transcripts(review, expected, heard_store)
    again = _misheard_in_company(records, expected, active_language)
    todo = [key for key in expected if key not in records or key in again]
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
    groups = {f"group-{index}": [clip_key] for index, clip_key in enumerate(todo)}
    state = gemini_batch.submit_job(
        state_path,
        key=api_key("paid"),
        model=active_model,
        display_prefix="appforkids-transcribe",
        rows=(
            {
                "key": row_key,
                "request": gemini_speech.transcribe_request(
                    [review / f"{k}.mp3" for k in clip_keys],
                    active_language,
                    model=active_model,
                ),
            }
            for row_key, clip_keys in groups.items()
        ),
        metadata={
            "language": active_language.speech_code,
            "groups": groups,
            "digests": {key: _clip_digest(review, key) for key in todo},
        },
        collect_hint="use transcribe-batch-collect",
        job_label="transcription batch",
        summary=(
            f"Submitting {len(todo)} transcription batch row(s) as {{display}} (est. ${est:.4f})"
        ),
    )
    print(f"{state['job']} queued. Use transcribe-batch-collect {review} to check or collect it.")


def transcribe_batch_collect(
    review: Path,
    job: str | None = None,
    *,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
    heard_store: HeardClips | None = None,
) -> list[str]:
    """Check a queued transcription Batch job; once done, save transcripts.json and flag diffs."""
    _require_gemini_engine(engine, "transcribe-batch-collect")
    active_language = language or _default_language()
    state_path = review / "transcribe-batch.json"

    def _validate(state: dict[str, Any]) -> None:
        if not isinstance(state["groups"], dict) or any(
            not isinstance(gk, str)
            or not gk
            or not isinstance(gv, list)
            or not all(isinstance(item, str) and item for item in gv)
            for gk, gv in state["groups"].items()
        ):
            raise DataError(f"{state_path}: invalid transcription batch state types")
        _validate_batch_language(state, active_language, state_path)

    collected = gemini_batch.collect_job(
        state_path,
        key=lambda: api_key("paid"),
        required_fields={"groups"},
        optional_fields={"language", "digests"},
        label="transcribe batch state",
        job=job,
        validate=_validate,
    )
    if collected is None:
        return []
    state = collected.state

    expected = _load_review_entries(review / "review.json")
    transcripts_path = review / "transcripts.json"
    records = _saved_transcripts(review, expected, heard_store)
    heard = {key: record["text"] for key, record in records.items()}
    submitted = state.get("digests", {})
    if not isinstance(submitted, dict) or any(
        not isinstance(k, str) or not isinstance(v, str) for k, v in submitted.items()
    ):
        raise DataError(f"{state_path}: expected digests to map clip keys to hashes")
    groups: dict[str, list[str]] = state["groups"]
    missing = [key for key in groups if any(clip not in heard for clip in groups[key])]
    for row in collected.rows:
        row_key = row.get("key")
        if row_key not in groups:
            continue
        clip_keys = groups[row_key]
        alone = {"alone": "yes"} if len(clip_keys) == 1 else {}
        try:
            texts = gemini_speech.parse_batch_transcript_row(
                state["model"], row_key, row["response"], len(clip_keys)
            )
        except (KeyError, IndexError, TypeError, ValueError, DataError) as error:
            print(f"{row_key}: {error}", file=sys.stderr)
            continue
        answers = {
            clip_key: {
                "text": text,
                "sha256": submitted.get(clip_key) or _clip_digest(review, clip_key),
                "model": state["model"],
                "date": _now(),
                **alone,
            }
            for clip_key, text in zip(clip_keys, texts, strict=True)
            if clip_key not in heard or (alone and records[clip_key].get("alone") != "yes")
        }
        # An answer about a recording that changed since it was sent says nothing about the clip.
        current = _saved_hearings(review, answers, answers)
        records |= current
        heard |= {key: record["text"] for key, record in current.items()}
        save_review(transcripts_path, records)
        if heard_store is not None:
            heard_store.save(TRANSCRIBE, current)
        if row_key in missing and all(clip in heard for clip in clip_keys):
            missing.remove(row_key)
    if missing:
        raise DataError(f"No usable Batch transcript for: {', '.join(missing)}")
    return _flag_transcripts(review, expected, heard, active_language)


def evaluate_language_check(
    expected_text: str, heard: Heard, language: SpeechLanguage
) -> str | None:
    """Return a failure reason when an unhinted check hears the wrong language or a look-alike.

    A clip with a digit or maths symbol also needs the spoken-words check, where every spoken
    number or symbol reports its own language (an English « five plus five » inside French words
    still tags the whole clip « fr »). Every sentence of the text must be heard: a clip can speak
    the right language and still say its neighbour's words.
    """
    detected = language_code(heard.language)
    if detected != language.primary_language:
        return f"heard as {detected or 'unknown'} instead of {language.primary_language}"
    spoken_words: list[str] = []
    if needs_number_check(expected_text):
        if heard.numbers is None:
            return "numbers and symbols not checked (need a spoken-words-v2 check)"
        same_words = language.comparable(heard.text) == language.comparable(expected_text)
        if not heard.numbers and DIGIT.search(expected_text) and not same_words:
            return "no spoken number reported for a clip with digits"
        for spoken, number_language in heard.numbers:
            if language_code(number_language) != language.primary_language:
                return (
                    f"number or symbol {spoken!r} spoken as {number_language or 'unknown'} "
                    f"instead of {language.primary_language}"
                )
            spoken_words.append(spoken)
    unheard = unheard_sentence(expected_text, heard.text)
    if unheard is not None:
        return f"does not say {unheard!r}"
    unspelled = unspelled_ending(expected_text, heard.text)
    if unspelled is not None:
        return f"does not spell out {unspelled!r}"
    changed = language.changed_number(expected_text, heard.text)
    # A list without commas runs together: « cent cinquante-sept cent septante-cinq » reads as
    # 57, 775. The numbers reported one by one then settle it.
    if changed is not None and not language.same_numbers(expected_text, heard.text, spoken_words):
        return f"says {changed[1]} instead of {changed[0]}"
    foreign = language.foreign_number(expected_text, " . ".join([heard.text, *spoken_words]))
    if foreign is not None:
        return f"says {foreign!r}, not the Belgian form"
    return language.lookalike_finding(expected_text, " ".join([heard.text, *spoken_words]))


def heard_from_record(record: dict[str, Any]) -> Heard:
    numbers: tuple[tuple[str, str], ...] | None = None
    if record.get("check") == SPOKEN_WORDS_CHECK and isinstance(record.get("numbers"), list):
        numbers = tuple((item["spoken"], item["language"]) for item in record["numbers"])
    return Heard(text=record["transcript"], language=record["language"], numbers=numbers)


def _result_record(heard: Heard, engine: str, model: str, sha256: str) -> dict[str, Any]:
    record: dict[str, Any] = {
        "transcript": heard.text,
        "language": heard.language or "",
        "engine": engine,
        "model": model,
        "date": _now(),
        "sha256": sha256,
    }
    if heard.numbers is not None:
        record["check"] = SPOKEN_WORDS_CHECK
        record["numbers"] = [{"spoken": word, "language": lang} for word, lang in heard.numbers]
    return record


def _saved_checks(
    target: Path, keys: Iterable[str], results_path: Path, heard_store: HeardClips | None
) -> dict[str, dict[str, Any]]:
    local = _load_language_check_results(results_path) if results_path.exists() else {}
    stored = heard_store.load(LANGUAGE_CHECK) if heard_store else {}
    return _saved_hearings(target, {*keys, *local}, stored, local)


def _result_is_current(record: dict[str, Any] | None, text: str) -> bool:
    """A saved result serves a clip unless its text needs the spoken-words check it lacks."""
    if record is None:
        return False
    return not needs_number_check(text) or record.get("check") == SPOKEN_WORDS_CHECK


def _clip_lacks_number_check(entry: dict[str, Any], language: SpeechLanguage) -> bool:
    """Whether a clip's text has digits or symbols and its approval has no spoken-words check."""
    if not needs_number_check(entry["text"]):
        return False
    approval = entry.get("approval")
    record = approval.get("languageCheck") if isinstance(approval, dict) else None
    if isinstance(record, dict):
        if record.get("check") == SPOKEN_WORDS_CHECK:
            return False
        settings = entry.get("settings")
        if (
            record.get("status") == AMBIGUOUS_SHORT_WORD
            and isinstance(settings, dict)
            and settings.get("language") == language.speech_code
        ):
            return False
    return True


def _load_clip_targets(target: Path) -> tuple[dict[str, dict[str, Any]], bool]:
    manifest_path = target / "manifest.json"
    if manifest_path.exists():
        manifest = read_json(manifest_path)
        if not isinstance(manifest, dict) or not isinstance(manifest.get("clips"), dict):
            raise DataError(f"{manifest_path}: expected clips object")
        clips = manifest["clips"]
        for clip_key, entry in clips.items():
            if (
                not isinstance(clip_key, str)
                or not clip_key
                or not isinstance(entry, dict)
                or not isinstance(entry.get("text"), str)
                or not entry["text"].strip()
            ):
                raise DataError(f"{manifest_path}: {clip_key!r}: clip must include non-empty text")
        return clips, True
    return _load_review_entries(target / "review.json"), False


def _resolve_state_dir(target: Path, state_dir: Path | None) -> Path:
    resolved = state_dir or target
    if state_dir is None and in_app_audio(target):
        raise DataError("Pass --state-dir outside the app's audio assets when checking a manifest")
    return resolved


def _flag_language_checks(
    expected: dict[str, dict[str, Any]],
    results: dict[str, dict[str, Any]],
    language: SpeechLanguage,
) -> list[str]:
    flagged: list[str] = []
    expected = {key: entry for key, entry in expected.items() if key in results}
    for clip_key, entry in expected.items():
        heard = heard_from_record(results[clip_key])
        reason = evaluate_language_check(entry["text"], heard, language)
        if reason is not None:
            flagged.append(clip_key)
            numbers = ""
            if heard.numbers:
                numbers = "; numbers: " + ", ".join(f"{w!r} [{lang}]" for w, lang in heard.numbers)
            print(
                f"🌐 {clip_key}: {entry['text']!r} heard as {heard.language or 'unknown'}: "
                f"{heard.text!r}{numbers} ({reason})",
                flush=True,
            )
    print(f"{len(expected) - len(flagged)} of {len(expected)} clips passed spoken-language check")
    return flagged


def _approval_language_check(record: dict[str, Any]) -> dict[str, str]:
    """The part of a language-check result that a clip's approval keeps."""
    kept = {
        "engine": record["engine"],
        "model": record["model"],
        "heard": record["language"],
        "date": record["date"][:10],
    }
    if heard_from_record(record).numbers is not None:
        kept["check"] = SPOKEN_WORDS_CHECK
    return kept


def _stamp_manifest_language_checks(
    manifest_path: Path,
    results: dict[str, dict[str, Any]],
    language: SpeechLanguage,
) -> int:
    manifest = read_json(manifest_path)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("clips"), dict):
        raise DataError(f"{manifest_path}: expected clips object")
    clips = manifest["clips"]
    updated = 0
    for clip_key, entry in clips.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("text"), str):
            raise DataError(f"{manifest_path}: {clip_key!r}: clip must include text")
        approval = entry.get("approval")
        if not isinstance(approval, dict):
            raise DataError(f"{manifest_path}: {clip_key!r}: clip missing approval object")
        record = results.get(clip_key)
        if not isinstance(record, dict):
            continue
        heard = heard_from_record(record)
        if evaluate_language_check(entry["text"], heard, language) is not None:
            continue
        approval["languageCheck"] = _approval_language_check(record)
        updated += 1
    save_review(manifest_path, manifest)
    return updated


def bundle(
    review: Path,
    audio: Path,
    approved_by: str,
    *,
    language: SpeechLanguage,
    heard_store: HeardClips,
    only: Iterable[str] = (),
) -> int:
    """Copy a review folder's approved clips into the app, with their approvals and hearings.

    Nothing is written unless every clip is unchanged since it was recorded and both hearings,
    `transcribe` and a passing `language-check`, heard exactly that recording.
    """
    nonempty(approved_by, "--by")
    entries = _load_review_entries(review / "review.json")
    keys = list(only) or list(entries)
    unknown = [key for key in keys if key not in entries]
    if unknown:
        raise DataError(f"{review}: no clip {', '.join(unknown)}")
    transcripts = _saved_transcripts(review, keys, heard_store)
    checks = _saved_checks(review, keys, review / "language-check.json", heard_store)
    manifest_path = audio / "manifest.json"
    manifest = read_json(manifest_path)
    today = datetime.date.today().isoformat()
    bundled: dict[str, dict[str, Any]] = {}
    problems = []
    for key in keys:
        if key not in transcripts:
            problems.append(f"{key}: run transcribe on this recording first")
            continue
        if key not in checks:
            problems.append(f"{key}: run language-check on this recording first")
            continue
        text = entries[key]["text"]
        reason = evaluate_language_check(text, heard_from_record(checks[key]), language)
        if reason is not None:
            problems.append(f"{key}: language-check {reason}")
            continue
        if manifest["required"].get(key, text) != text:
            problems.append(f"{key}: the app requires other words for this clip")
            continue
        read = {name: entries[key].get(name) for name in ("text", "settings")}
        bundled[key] = {
            **read,
            "approval": {
                **read,
                "by": approved_by,
                "date": today,
                "sha256": entries[key].get("sha256"),
                "languageCheck": _approval_language_check(checks[key]),
            },
        }
        try:
            _check_clip(key, bundled[key], review / f"{key}.mp3", language)
        except DataError as error:
            problems.append(str(error))
    if problems:
        raise DataError("Nothing bundled:\n" + "\n".join(problems))

    for key in keys:
        (audio / f"{key}.mp3").write_bytes((review / f"{key}.mp3").read_bytes())
    manifest["clips"].update(bundled)
    save_review(manifest_path, manifest)
    # A later take under the same key may have replaced the hearing of the approved one.
    heard_store.save(TRANSCRIBE, {key: transcripts[key] for key in keys})
    heard_store.save(LANGUAGE_CHECK, {key: checks[key] for key in keys})
    return len(keys)


def prune_heard(audio: Path, heard_store: HeardClips) -> int:
    """Drop saved hearings of recordings the app does not bundle, such as rejected takes."""
    clips = read_json(audio / "manifest.json")["clips"]
    return heard_store.prune({key: clip["approval"]["sha256"] for key, clip in clips.items()})


def _hear_clips(
    target: Path,
    keys: list[str],
    results: dict[str, dict[str, Any]],
    results_path: Path,
    model: str,
    *,
    service_tier: ServiceTier,
    max_budget_usd: float | None,
    engine: SpeechEngine,
    budget: BudgetTracker | None = None,
    heard_store: HeardClips | None = None,
) -> list[str]:
    """Hear each clip live, saving every result as it comes; returns the clips without a verdict.

    Pass one `budget` to every hearing of a run, so together they stay within its limit.
    """
    if not keys:
        return []
    credentials: list[tuple[Tier, str]] | None = None
    exhausted: set[tuple[Tier, str]] = set()
    active_model = engine.default_language_check_model if model == "auto" else model
    if isinstance(engine, GeminiEngine):
        budget = budget or BudgetTracker(max_budget_usd)
        chain = (
            gemini_speech.LANGUAGE_CHECK_CHAIN
            if model in ("auto", LANGUAGE_CHECK_MODEL)
            else (model,)
        )
        credentials = live_keys(chain)

    unheard: list[str] = []
    for done, clip_key in enumerate(keys, start=1):
        clip_path = target / f"{clip_key}.mp3"
        digest = _clip_digest(target, clip_key)
        try:
            if isinstance(engine, GeminiEngine):
                heard_list = engine.transcribe_group(
                    [clip_path],
                    None,
                    model,
                    service_tier=service_tier,
                    budget=budget,
                    keys=credentials,
                    exhausted=exhausted,
                )
            else:
                heard_list = engine.transcribe_group(
                    [clip_path],
                    None,
                    model,
                    max_budget_usd=max_budget_usd,
                    service_tier=service_tier,
                )
        except NoVerdict as error:
            print(f"? {clip_key}: {error}", file=sys.stderr, flush=True)
            unheard.append(clip_key)
        else:
            results[clip_key] = _result_record(heard_list[0], engine.name, active_model, digest)
            save_review(results_path, results)
            if heard_store is not None:
                heard_store.save(LANGUAGE_CHECK, {clip_key: results[clip_key]})
        if done % 25 == 0 or done == len(keys):
            print(f"{done}/{len(keys)} language-checked", flush=True)
    if budget is not None and (budget.free_requests or budget.paid_requests):
        print(
            f"Estimated language-check spend: ${budget.spent_usd:.4f} "
            f"(free calls: {budget.free_requests}, paid calls: {budget.paid_requests})",
            file=sys.stderr,
            flush=True,
        )
    return unheard


def _queue_language_check(
    target: Path,
    keys: list[str],
    state_path: Path,
    model: str,
    *,
    language: SpeechLanguage,
    budget: BudgetTracker,
    collect_hint: str,
) -> float:
    """Queue a Paid Batch job that hears each clip in its own row; returns its estimated USD."""
    clips = {key: target / f"{key}.mp3" for key in keys}
    total_seconds = sum(mp3_seconds(clip.read_bytes(), clip) for clip in clips.values())
    est = estimate_stt_usd(total_seconds, len(keys), model, tier="paid", mode="batch")
    budget.reserve(est, tier="paid", description=f"Language-check batch {model}")
    state = gemini_batch.submit_job(
        state_path,
        key=api_key("paid"),
        model=model,
        display_prefix="appforkids-langcheck",
        rows=(
            {"key": key, "request": gemini_speech.language_check_request(clip, model=model)}
            for key, clip in clips.items()
        ),
        metadata={
            "language": language.speech_code,
            "keys": keys,
            "digests": {key: _clip_digest(target, key) for key in keys},
        },
        collect_hint=collect_hint,
        job_label="language-check batch",
        summary=f"Submitting {len(keys)} language-check batch row(s) as {{display}} (est. ${est:.4f})",
    )
    print(f"{state['job']} queued: {collect_hint} to check or collect it.")
    return est


def _collect_language_check(
    target: Path,
    expected: dict[str, dict[str, Any]],
    results: dict[str, dict[str, Any]],
    results_path: Path,
    state_path: Path,
    *,
    language: SpeechLanguage,
    job: str | None = None,
    second_hearing: bool = False,
    heard_store: HeardClips | None = None,
) -> list[str] | None:
    """Add a queued job's answers to `results`; returns its clips still without a verdict.

    Returns None while the job runs. Only a `second_hearing` replaces another model's answer.
    """

    def _validate(state: dict[str, Any]) -> None:
        if (
            not isinstance(state["keys"], list)
            or not all(isinstance(k, str) and k for k in state["keys"])
            or not isinstance(state.get("digests", {}), dict)
        ):
            raise DataError(f"{state_path}: invalid language-check batch state types")
        _validate_batch_language(state, language, state_path)

    collected = gemini_batch.collect_job(
        state_path,
        key=lambda: api_key("paid"),
        required_fields={"keys"},
        optional_fields={"language", "digests"},
        label="language-check batch state",
        job=job,
        validate=_validate,
    )
    if collected is None:
        return None
    state = collected.state
    pending = {
        key
        for key in state["keys"]
        if not _result_is_current(results.get(key), expected.get(key, {}).get("text", ""))
        or (second_hearing and results[key]["model"] != state["model"])
    }
    heard_now: dict[str, dict[str, Any]] = {}
    submitted = state.get("digests", {})
    for row in collected.rows:
        clip_key = row.get("key")
        if not isinstance(clip_key, str) or clip_key not in pending:
            continue
        try:
            heard = gemini_speech.parse_batch_language_check_row(state["model"], row["response"])
        except (NoVerdict, KeyError, IndexError, TypeError, ValueError) as error:
            print(f"{clip_key}: {error}", file=sys.stderr)
            continue
        # The answer is about the recording that was sent, even if the clip changed since.
        digest = submitted.get(clip_key) or _clip_digest(target, clip_key)
        heard_now[clip_key] = _result_record(heard, "gemini", state["model"], digest)
        pending.remove(clip_key)
    current = _saved_hearings(target, heard_now, heard_now)
    if heard_store is not None:
        heard_store.save(LANGUAGE_CHECK, current)
    pending |= heard_now.keys() - current.keys()
    results |= current
    save_review(results_path, results)
    return [key for key in expected if key in pending]


def _second_batch_path(results_path: Path) -> Path:
    return results_path.with_name("language-check-second-batch.json")


def _hear_again(
    target: Path,
    expected: dict[str, dict[str, Any]],
    results: dict[str, dict[str, Any]],
    results_path: Path,
    unheard: list[str],
    model: str,
    *,
    language: SpeechLanguage,
    engine: SpeechEngine,
    service_tier: ServiceTier,
    max_budget_usd: float | None,
    budget: BudgetTracker | None,
    heard_store: HeardClips | None,
) -> None:
    """Hear the failing and unheard clips with a second `model`, whose verdict then counts.

    More than LIVE_SECOND_CLIPS go to a Batch job, which the next run of the same command collects.
    """
    state_path = _second_batch_path(results_path)
    come_back = "run the same command again"
    asked: set[str] = set()
    if state_path.exists():
        asked = set(read_json(state_path).get("keys", ()))
        collected = _collect_language_check(
            target,
            expected,
            results,
            results_path,
            state_path,
            language=language,
            second_hearing=True,
            heard_store=heard_store,
        )
        if collected is None:
            print(f"{len(asked)} clip(s) still wait for {model}: {come_back} to collect them")
            return
        state_path.unlink()  # so clips that are recorded again can be queued again
    again = [
        key
        for key, entry in expected.items()
        if key not in asked
        and (
            key in unheard
            or (
                key in results
                and results[key]["model"] != model
                and evaluate_language_check(
                    entry["text"], heard_from_record(results[key]), language
                )
            )
        )
    ]
    if again:
        print(f"Hearing {len(again)} clip(s) again with {model}", flush=True)
    if isinstance(engine, GeminiEngine) and len(again) > LIVE_SECOND_CLIPS:
        budget = budget or BudgetTracker(max_budget_usd)
        if budget.max_budget_usd:  # Batch is Paid: without a budget, free live calls hear them
            _queue_language_check(
                target,
                again,
                state_path,
                model,
                language=language,
                budget=budget,
                collect_hint=come_back,
            )
            return
    _hear_clips(
        target,
        again,
        results,
        results_path,
        model,
        service_tier=service_tier,
        max_budget_usd=max_budget_usd,
        engine=engine,
        budget=budget,
        heard_store=heard_store,
    )


def _finish_language_check(
    target: Path,
    expected: dict[str, dict[str, Any]],
    results: dict[str, dict[str, Any]],
    results_path: Path,
    unheard: list[str],
    *,
    language: SpeechLanguage,
    engine: SpeechEngine,
    second_model: str | None,
    service_tier: ServiceTier,
    max_budget_usd: float | None,
    record_manifest: Path | None,
    budget: BudgetTracker | None = None,
    heard_store: HeardClips | None = None,
) -> list[str]:
    """Hear failing clips again with `second_model`, stamp the passes and flag the rest.

    A cheap model fails some good clips, so with a second model only its verdict counts for them.
    Clips no model could hear are named and returned with the flagged ones: they have not passed.
    """
    if second_model is not None:
        try:
            _hear_again(
                target,
                expected,
                results,
                results_path,
                unheard,
                second_model,
                language=language,
                engine=engine,
                service_tier=service_tier,
                max_budget_usd=max_budget_usd,
                budget=budget,
                heard_store=heard_store,
            )
        except (DataError, LimitError) as error:
            # An outage or spent budget must not hide the verdicts that are already in.
            print(f"Second hearing stopped, run again to resume: {error}", file=sys.stderr)
            if (queued := _second_batch_path(results_path)).exists():
                print(
                    f"If the job itself failed, delete {queued} to queue it again", file=sys.stderr
                )
        unheard = [
            key
            for key in unheard
            if not _result_is_current(results.get(key), expected[key]["text"])
        ]
    if record_manifest is not None:
        stamped = _stamp_manifest_language_checks(record_manifest, results, language)
        print(f"Stamped languageCheck on {stamped} passing clips in {record_manifest}", flush=True)
    flagged = _flag_language_checks(expected, results, language)
    if unheard:
        print(f"No verdict, hear again or re-record: {', '.join(unheard)}", flush=True)
    return flagged + [key for key in unheard if key not in flagged]


def language_check(
    target: Path,
    model: str = LANGUAGE_CHECK_MODEL,
    *,
    service_tier: ServiceTier = DEFAULT_PAID_SERVICE_TIER,
    max_budget_usd: float | None = None,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
    state_dir: Path | None = None,
    record_manifest: Path | None = None,
    needs_number_check_only: bool = False,
    second_model: str | None = None,
    heard_store: HeardClips | None = None,
) -> list[str]:
    """Run an unhinted spoken-language check on each clip (1 clip/request) and flag mismatches.

    `needs_number_check_only` limits the run to clips with digits or maths symbols whose manifest
    approval lacks a spoken-words-v2 check. `second_model` hears the failing clips once more.
    """
    active_language = language or _default_language()
    active_engine = engine or _DEFAULT_ENGINE
    expected, _ = _load_clip_targets(target)
    if needs_number_check_only:
        expected = {
            k: e for k, e in expected.items() if _clip_lacks_number_check(e, active_language)
        }
        print(f"{len(expected)} clips with digits or symbols lack the spoken-words check")
    work_dir = _resolve_state_dir(target, state_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    results_path = work_dir / "language-check.json"
    results = _saved_checks(target, expected, results_path, heard_store)
    todo = [
        key for key in expected if not _result_is_current(results.get(key), expected[key]["text"])
    ]
    if len(todo) > LIVE_CHECK_CLIPS and isinstance(active_engine, GeminiEngine):
        print(
            f"{len(todo)} clips one by one will wait on the rate limit; "
            "language-check-batch-submit is faster",
            file=sys.stderr,
            flush=True,
        )
    budget = BudgetTracker(max_budget_usd) if isinstance(active_engine, GeminiEngine) else None
    unheard = _hear_clips(
        target,
        todo,
        results,
        results_path,
        model,
        service_tier=service_tier,
        max_budget_usd=max_budget_usd,
        engine=active_engine,
        budget=budget,
        heard_store=heard_store,
    )
    return _finish_language_check(
        target,
        expected,
        results,
        results_path,
        unheard,
        language=active_language,
        engine=active_engine,
        second_model=second_model,
        service_tier=service_tier,
        max_budget_usd=max_budget_usd,
        record_manifest=record_manifest,
        budget=budget,
        heard_store=heard_store,
    )


def language_check_batch_submit(
    target: Path,
    model: str = LANGUAGE_CHECK_MODEL,
    *,
    max_budget_usd: float | None = None,
    state_dir: Path | None = None,
    language: SpeechLanguage | None = None,
    engine: SpeechEngine | None = None,
    needs_number_check_only: bool = False,
    heard_store: HeardClips | None = None,
) -> float:
    """Queue a Paid Batch job (1 clip/row) of unhinted checks; returns its estimated USD cost."""
    _require_gemini_engine(engine, "language-check-batch-submit")
    active_language = language or _default_language()
    expected, _ = _load_clip_targets(target)
    if needs_number_check_only:
        expected = {
            k: e for k, e in expected.items() if _clip_lacks_number_check(e, active_language)
        }
    work_dir = _resolve_state_dir(target, state_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    state_path = work_dir / "language-check-batch.json"
    gemini_batch.ensure_no_pending_job(
        state_path, "use language-check-batch-collect", label="language-check batch"
    )
    results_path = work_dir / "language-check.json"
    results = _saved_checks(target, expected, results_path, heard_store)
    todo = [
        key for key in expected if not _result_is_current(results.get(key), expected[key]["text"])
    ]
    if not todo:
        print("All clips are already language-checked.")
        return 0.0
    return _queue_language_check(
        target,
        todo,
        state_path,
        model,
        language=active_language,
        budget=BudgetTracker(max_budget_usd),
        collect_hint="use language-check-batch-collect",
    )


def language_check_batch_collect(
    target: Path,
    job: str | None = None,
    *,
    state_dir: Path | None = None,
    language: SpeechLanguage | None = None,
    record_manifest: Path | None = None,
    engine: SpeechEngine | None = None,
    needs_number_check_only: bool = False,
    second_model: str | None = None,
    service_tier: ServiceTier = DEFAULT_PAID_SERVICE_TIER,
    max_budget_usd: float | None = None,
    heard_store: HeardClips | None = None,
) -> list[str]:
    """Collect a queued spoken-language Batch job, save language-check.json, and flag mismatches.

    Rows without a usable answer do not stop the others from being scored.
    """
    _require_gemini_engine(engine, "language-check-batch-collect")
    active_language = language or _default_language()
    expected, _ = _load_clip_targets(target)
    if needs_number_check_only:
        expected = {
            k: e for k, e in expected.items() if _clip_lacks_number_check(e, active_language)
        }
    work_dir = _resolve_state_dir(target, state_dir)
    state_path = work_dir / "language-check-batch.json"

    results_path = work_dir / "language-check.json"
    results = _saved_checks(target, expected, results_path, heard_store)
    collected = _collect_language_check(
        target,
        expected,
        results,
        results_path,
        state_path,
        language=active_language,
        job=job,
        heard_store=heard_store,
    )
    if collected is None:
        return []
    return _finish_language_check(
        target,
        expected,
        results,
        results_path,
        collected,
        language=active_language,
        engine=engine or _DEFAULT_ENGINE,
        second_model=second_model,
        service_tier=service_tier,
        max_budget_usd=max_budget_usd,
        record_manifest=record_manifest,
        heard_store=heard_store,
    )


def audit(state_dir: Path, *, max_budget_usd: float | None, second_model: str) -> int:
    """Check every bundled clip of every app, hearing only recordings with no saved answer.

    The first run queues those, later runs with the same `state_dir` collect them. Returns 0 only
    when every app is collected and all its clips passed.
    """
    app_ids = [app.id for app in registry().user_apps()]
    left = max_budget_usd
    status = 0
    for position, app_id in enumerate(app_ids):
        language = languages.speech_for_app(app_id)
        target, work_dir = audio_dir(app_id), state_dir / app_id
        heard_store = heard_clips(app_id)
        print(f"== {app_id}", flush=True)
        queued = (work_dir / "language-check-batch.json").exists()
        if not queued:
            spent = language_check_batch_submit(
                target,
                max_budget_usd=left,
                state_dir=work_dir,
                language=language,
                heard_store=heard_store,
            )
            left = None if left is None else max(0.0, left - spent)
            if spent:
                status = 1
                continue
        # Each app's second hearing gets an equal share, so all of them stay within the budget.
        share = None if left is None else left / (len(app_ids) - position)
        # With nothing queued every clip already has an answer, so the live check only scores them.
        score = functools.partial(
            language_check_batch_collect if queued else language_check, target
        )
        flagged = score(
            state_dir=work_dir,
            language=language,
            second_model=second_model,
            max_budget_usd=share,
            heard_store=heard_store,
        )
        left = None if left is None or share is None else left - share
        if flagged:
            print(f"Re-record or review: {', '.join(flagged)}", file=sys.stderr)
        still_running = queued and not (work_dir / "language-check.json").exists()
        if flagged or still_running:
            status = 1
    return status


# Above this many clips a live check mostly waits on the per-minute limit (#285).
LIVE_CHECK_CLIPS = 25
# A second hearing is a Batch job above this many clips: hearing 42 live once took 3 h 48.
LIVE_SECOND_CLIPS = 5
SECOND_MODEL = "gemini-3.8-flash"
SECOND_MODEL_HELP = f"hear failing clips once more with this model (default: {SECOND_MODEL})"
NEEDS_NUMBER_HELP = (
    "only clips with digits or maths symbols whose manifest languageCheck is not spoken-words-v2"
)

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
    generation.add_argument("--model", default="auto", help="auto (Lite then Flash) or model ID")
    generation.add_argument("--batch-characters", type=int, default=BATCH_CHARACTERS)
    generation.add_argument(
        "--carrier",
        action="store_true",
        help="anchor each lone word behind a short target-language carrier phrase and cut it out",
    )
    generation.add_argument("--rpm", type=float, help=RPM_HELP)
    generation.add_argument(
        "--service-tier",
        choices=SERVICE_TIERS,
        default=DEFAULT_PAID_SERVICE_TIER,
        help="paid-tier service tier after Free tier is exhausted (default: flex, 50%% off)",
    )
    budget_help = "max Paid USD to spend on this job (0 for Free-only; else GEMINI_MAX_BUDGET_USD)"
    generation.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)

    planning = commands.add_parser(
        "plan", help="estimate calls, remaining daily requests, and Paid USD cost"
    )
    planning.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    planning.add_argument("--model", default="auto", help="auto (Lite then Flash) or model ID")
    planning.add_argument("--batch-characters", type=int, default=BATCH_CHARACTERS)

    transcription = commands.add_parser(
        "transcribe", help="transcribe a review folder's clips and flag the ones that differ"
    )
    transcription.add_argument("review", type=Path, help="a folder written by generate")
    transcription.add_argument(
        "--model",
        default="auto",
        help="auto (3.5-flash-lite then 3.8-flash) or a specific speech audio model",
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

    lang_check = commands.add_parser(
        "language-check",
        help="transcribe each clip without a language hint (1/req) and flag wrong-language audio",
    )
    lang_check.add_argument("target", type=Path, help="review folder or app audio folder")
    lang_check.add_argument("--model", default="auto", help="audio model (default: 3.5-flash-lite)")
    lang_check.add_argument("--rpm", type=float, help=RPM_HELP)
    lang_check.add_argument("--state-dir", type=Path, help="folder for language-check.json")
    lang_check.add_argument("--needs-number-check", action="store_true", help=NEEDS_NUMBER_HELP)
    lang_check.add_argument(
        "--record-manifest", type=Path, help="stamp languageCheck on passing clips in this manifest"
    )
    lang_check.add_argument(
        "--service-tier",
        choices=SERVICE_TIERS,
        default=DEFAULT_PAID_SERVICE_TIER,
        help="paid-tier service tier after Free tier is exhausted (default: flex, 50%% off)",
    )
    lang_check.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    lang_check.add_argument("--second-model", nargs="?", const=SECOND_MODEL, help=SECOND_MODEL_HELP)

    lang_sub = commands.add_parser(
        "language-check-batch-submit",
        help="queue a Paid Batch job (1 clip/row) to run unhinted spoken-language checks",
    )
    lang_sub.add_argument("target", type=Path, help="review folder or app audio folder")
    lang_sub.add_argument("--model", default=LANGUAGE_CHECK_MODEL, help="a Gemini audio model")
    lang_sub.add_argument("--state-dir", type=Path, help="folder for language-check batch state")
    lang_sub.add_argument("--needs-number-check", action="store_true", help=NEEDS_NUMBER_HELP)
    lang_sub.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)

    lang_col = commands.add_parser(
        "language-check-batch-collect",
        help="collect a queued spoken-language Batch job and flag wrong-language clips",
    )
    lang_col.add_argument("target", type=Path, help="review folder or app audio folder")
    lang_col.add_argument("--state-dir", type=Path, help="folder used in submit")
    lang_col.add_argument("--job", help="batches/… name, if submit lost the response")
    lang_col.add_argument("--needs-number-check", action="store_true", help=NEEDS_NUMBER_HELP)
    lang_col.add_argument(
        "--record-manifest", type=Path, help="stamp languageCheck on passing clips in this manifest"
    )

    lang_col.add_argument("--second-model", nargs="?", const=SECOND_MODEL, help=SECOND_MODEL_HELP)
    lang_col.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)

    auditing = commands.add_parser(
        "audit",
        help="check every bundled clip, hearing only new recordings: run to queue, again to collect",
    )
    auditing.add_argument("state_dir", type=Path, help="a new folder for this audit")
    auditing.add_argument("--second-model", default=SECOND_MODEL, help=SECOND_MODEL_HELP)
    auditing.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)

    submission = commands.add_parser(
        "batch-submit",
        help="queue one Gemini Batch job, one request per distinct text, half the live price",
    )
    submission.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    submission.add_argument("output", type=Path, help="new folder outside the app's assets")
    submission.add_argument(
        "--model", choices=gemini_speech.TTS_CHAIN, default=gemini_speech.TTS_CHAIN[0]
    )
    submission.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)

    collection = commands.add_parser(
        "batch-collect", help="check a queued Batch job; once done, write its clips for review"
    )
    collection.add_argument("output", type=Path, help="the folder given to batch-submit")
    collection.add_argument("--job", help="batches/… name, if batch-submit lost the response")

    bundling = commands.add_parser(
        "bundle", help="copy a review folder's approved clips into the app with their approvals"
    )
    bundling.add_argument("review", type=Path, help="the folder of the approved clips")
    bundling.add_argument("--by", required=True, help="who approved the clips")
    bundling.add_argument(
        "--only", action="append", default=[], metavar="KEY", help="bundle only this clip; repeat"
    )

    pruning = commands.add_parser(
        "prune-heard", help="drop saved hearings of recordings the app does not bundle"
    )
    for command in (bundling, pruning):
        command.add_argument("--app", default=default_app_id(), help="registered app ID")

    engines = available_engines()
    for command in (
        generation,
        planning,
        transcription,
        transcribe_sub,
        transcribe_col,
        lang_check,
        lang_sub,
        lang_col,
        submission,
        collection,
    ):
        command.add_argument(
            "--app", default=default_app_id(), help="registered app ID; sets the speech language"
        )
        command.add_argument(
            "--engine",
            choices=engines,
            default="gemini",
            help="speech engine backend (default: gemini)",
        )
    args = parser.parse_args()
    try:
        if args.command == "audit":
            return audit(
                args.state_dir, max_budget_usd=args.max_budget_usd, second_model=args.second_model
            )
        active_language = languages.speech_for_app(args.app)
        if args.command == "check":
            check(args.audio_dir or audio_dir(args.app), active_language)
            return 0
        heard_store = heard_clips(args.app)
        if args.command == "bundle":
            count = bundle(
                args.review,
                audio_dir(args.app),
                args.by,
                language=active_language,
                heard_store=heard_store,
                only=args.only,
            )
            print(f"Bundled {count} clips")
            return 0
        if args.command == "prune-heard":
            print(f"Dropped {prune_heard(audio_dir(args.app), heard_store)} saved hearings")
            return 0
        active_engine = get_engine(args.engine)
        if args.command == "batch-collect":
            batch_collect(args.output, args.job, language=active_language, engine=active_engine)
        elif args.command == "batch-submit":
            batch_submit(
                read_texts(args.texts),
                args.output,
                args.model,
                max_budget_usd=args.max_budget_usd,
                language=active_language,
                engine=active_engine,
            )
        elif args.command == "transcribe-batch-submit":
            transcribe_batch_submit(
                args.review,
                args.model,
                max_budget_usd=args.max_budget_usd,
                language=active_language,
                engine=active_engine,
                heard_store=heard_store,
            )
        elif args.command == "transcribe-batch-collect":
            flagged = transcribe_batch_collect(
                args.review,
                args.job,
                language=active_language,
                engine=active_engine,
                heard_store=heard_store,
            )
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
                language=active_language,
                engine=active_engine,
                heard_store=heard_store,
            )
            if flagged:
                print(f"Regenerate or review: {', '.join(flagged)}", file=sys.stderr)
                return 1
        elif args.command == "language-check":
            if args.rpm is not None:
                set_rpm(args.rpm)
            flagged = language_check(
                args.target,
                args.model,
                service_tier=args.service_tier,
                max_budget_usd=args.max_budget_usd,
                language=active_language,
                engine=active_engine,
                state_dir=args.state_dir,
                record_manifest=args.record_manifest,
                needs_number_check_only=args.needs_number_check,
                second_model=args.second_model,
                heard_store=heard_store,
            )
            if flagged:
                print(f"Flagged by language check: {', '.join(flagged)}", file=sys.stderr)
                return 1
        elif args.command == "language-check-batch-submit":
            language_check_batch_submit(
                args.target,
                args.model,
                max_budget_usd=args.max_budget_usd,
                state_dir=args.state_dir,
                language=active_language,
                engine=active_engine,
                needs_number_check_only=args.needs_number_check,
                heard_store=heard_store,
            )
        elif args.command == "language-check-batch-collect":
            flagged = language_check_batch_collect(
                args.target,
                args.job,
                state_dir=args.state_dir,
                language=active_language,
                record_manifest=args.record_manifest,
                engine=active_engine,
                needs_number_check_only=args.needs_number_check,
                second_model=args.second_model,
                max_budget_usd=args.max_budget_usd,
                heard_store=heard_store,
            )
            if flagged:
                print(f"Flagged by language check: {', '.join(flagged)}", file=sys.stderr)
                return 1
        else:
            texts = read_texts(args.texts)
            if args.command == "plan":
                plan(
                    texts,
                    args.model,
                    args.batch_characters,
                    language=active_language,
                    engine=active_engine,
                )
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
                    language=active_language,
                    engine=active_engine,
                    use_carrier=args.carrier,
                )
    except (OSError, DataError, LimitError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
