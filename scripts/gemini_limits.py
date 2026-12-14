"""Rate limits, 429 quota classification, cost estimates, and budgets for Gemini API tools.

Per-minute rates come from <https://aistudio.google.com/docs/rate-limits#current-rate-limits>.
Limits are tracked separately per tier (`free` and `paid` Tier 1) and per model. Free-tier models
are tried first when a free-tier key is configured, daily quotas reset at midnight Pacific time,
and every Paid API call requires an explicit USD max budget (`--max-budget-usd` or
`GEMINI_MAX_BUDGET_USD`).
"""

import contextlib
import datetime
import json
import math
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

from gemini_credentials import Tier

# Per-minute rates follow https://aistudio.google.com/docs/rate-limits#current-rate-limits
# (checked 14 December 2026) and project-specific AI Studio rows. Stale dates warn rather than
# blocking: when a 429 reports daily RPD/TPD exhaustion, classify_429 triggers immediate failover
# down the tier/model ladder.
LIMITS_READ_ON = datetime.date(2026, 12, 14)
LIMITS_MAX_AGE_DAYS = 7
_warned_stale: set[tuple[Tier, str]] = set()

# Paid Tier 1: model -> (requests a minute, tokens a minute, requests a day)
GEMINI_LIMITS: dict[str, tuple[int, int, int]] = {
    "gemini-3.8-flash": (1_000, 2_000_000, 10_000),
    "gemini-3.5-flash-lite": (1_000, 2_000_000, 10_000),
    "gemini-transcribe-1": (150, 1_000_000, 1_500),
    "gemini-nano-banana-3": (100, 500_000, 1_000),
    "gemini-3.1-flash-lite-image": (100, 200_000, 1_000),
    "gemini-3.1-flash-image": (100, 200_000, 1_000),
    "gemini-3.8-flash-lite-tts": (10, 10_000, 100),
    "gemini-3.8-flash-tts": (10, 10_000, 100),
}

# Free Tier: model -> (requests a minute, tokens a minute, requests a day).
# Models omitted here (notably all Nano Banana image models) are not available on the Free tier.
FREE_GEMINI_LIMITS: dict[str, tuple[int, int, int]] = {
    "gemini-3.8-flash": (10, 250_000, 250),
    "gemini-3.5-flash-lite": (15, 250_000, 1_000),
    "gemini-transcribe-1": (30, 100_000, 300),
    "gemini-3.8-flash-lite-tts": (3, 10_000, 15),
    "gemini-3.8-flash-tts": (3, 10_000, 15),
}

# Run at this share of the per-minute limit, so retries and other callers have room.
PACING_SHARE = 0.6
# Stop after this share of the day's requests. Other callers of the same key (a second agent, the
# AI Studio playground) spend from the same limit and this script cannot see them.
DAILY_SHARE = 0.9
# Google resets the daily limit at midnight Pacific time.
RESET_ZONE = "America/Los_Angeles"
STATE_DIR = Path.home() / ".cache" / "appforkids"
MAX_RETRY_WAIT_SECONDS = 600
MAX_BUDGET_ENV = "GEMINI_MAX_BUDGET_USD"
PRICE_DOUBLING_DATE = datetime.date(2027, 1, 1)

# Paid Standard USD per 1M tokens: (input_per_1m, output_per_1m)
_TTS_PRICES_2026: dict[str, tuple[float, float]] = {
    "gemini-3.8-flash-lite-tts": (0.50, 6.00),
    "gemini-3.8-flash-tts": (0.50, 9.00),
}
_TTS_PRICES_2027: dict[str, tuple[float, float]] = {
    "gemini-3.8-flash-lite-tts": (1.00, 12.00),
    "gemini-3.8-flash-tts": (1.00, 18.00),
}
_STT_PRICES_2026: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.8-flash": (0.75, 3.75),
    "gemini-transcribe-1": (1.25, 7.50),
}
_STT_PRICES_2027: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.8-flash": (1.50, 7.50),
    "gemini-transcribe-1": (1.25, 7.50),
}
_IMAGE_PRICES: dict[str, dict[str, float]] = {
    "gemini-nano-banana-3": {"1K": 0.0336, "2K": 0.0504, "4K": 0.113},
    "gemini-3.1-flash-lite-image": {"1K": 0.0336},
    "gemini-3.1-flash-image": {"512": 0.045, "1K": 0.067, "2K": 0.101, "4K": 0.151},
}
_DAILY_TOKENS = (
    "perday",
    "per_day",
    "per day",
    "daily",
    "tokens_per_day",
    "requests_per_day",
    "limit: 0",
)


class LimitError(Exception):
    """A Gemini limit would be exceeded, or a model has no configured limits."""


class BudgetRequiredError(LimitError):
    """A Paid Gemini API call was attempted without a max USD budget."""


class BudgetExceededError(LimitError):
    """Estimated Paid Gemini API spend would exceed the configured max USD budget."""


@dataclass(frozen=True)
class RateLimitInfo:
    """Parsed details from an HTTP 429 RESOURCE_EXHAUSTED response."""

    retry_seconds: float
    is_daily_or_exhausted: bool
    summary: str


def _table_for(tier: Tier) -> dict[str, tuple[int, int, int]]:
    return FREE_GEMINI_LIMITS if tier == "free" else GEMINI_LIMITS


def supports_free_tier(model: str) -> bool:
    """Whether `model` is available on the Gemini API Free tier."""
    return model in FREE_GEMINI_LIMITS


def known_limits(
    model: str, today: datetime.date | None = None, tier: Tier = "paid"
) -> tuple[int, int, int]:
    """The stored (rpm, tpm, rpd) of `model` on `tier`; warns once if older than 7 days."""
    today = today or datetime.date.today()
    table = _table_for(tier)
    if model not in table:
        if tier == "free":
            raise LimitError(f"{model} is not available on the Gemini Free tier.")
        raise LimitError(
            f"No stored rate limit for {model}. Check "
            "https://aistudio.google.com/docs/rate-limits#current-rate-limits and add it to "
            "GEMINI_LIMITS, or pass --rpm."
        )
    age = (today - LIMITS_READ_ON).days
    if age > LIMITS_MAX_AGE_DAYS and (tier, model) not in _warned_stale:
        _warned_stale.add((tier, model))
        print(
            f"Warning: stored {tier}-tier rate limits for {model} are {age} days old "
            f"(read on {LIMITS_READ_ON}); verify against "
            "https://aistudio.google.com/docs/rate-limits#current-rate-limits.",
            file=sys.stderr,
            flush=True,
        )
    return table[model]


def default_rpm(model: str, today: datetime.date | None = None, tier: Tier = "paid") -> int:
    """The requests a minute to run `model` at on `tier`: PACING_SHARE of its stored limit."""
    return max(1, int(known_limits(model, today, tier)[0] * PACING_SHARE))


def daily_budget(model: str, today: datetime.date | None = None, tier: Tier = "paid") -> int:
    """The requests a day this machine may send to `model` on `tier`."""
    return math.floor(known_limits(model, today, tier)[2] * DAILY_SHARE)


def reset_day(now: datetime.datetime | None = None) -> str:
    """The limit's day: the date in Pacific time, as Google resets at midnight there."""
    zone = ZoneInfo(RESET_ZONE)
    return (now or datetime.datetime.now(zone)).astimezone(zone).date().isoformat()


def _state_path(kind: str, model: str, tier: Tier = "paid") -> Path:
    prefix = f"gemini-{kind}-free-" if tier == "free" else f"gemini-{kind}-"
    return STATE_DIR / f"{prefix}{re.sub(r'[^a-z0-9.-]', '_', model.lower())}"


def _read_usage(model: str, tier: Tier = "paid") -> dict[str, Any]:
    try:
        data = json.loads(_state_path("usage", model, tier).read_text())
    except (
        OSError,
        ValueError,
    ) as _error:  # `as` keeps the parentheses: python3 on the build is older
        return {}
    return data if isinstance(data, dict) and data.get("day") == reset_day() else {}


def used_today(model: str, tier: Tier = "paid") -> int:
    """Requests sent to `model` on `tier` since the last reset, as this machine counted them."""
    return int(_read_usage(model, tier).get("count", 0))


def remaining_today(model: str, today: datetime.date | None = None, tier: Tier = "paid") -> int:
    """Requests this machine may still send to `model` on `tier` today (0 once spent)."""
    if tier == "free" and not supports_free_tier(model):
        return 0
    if _read_usage(model, tier).get("spent"):
        return 0
    return max(0, daily_budget(model, today, tier) - used_today(model, tier))


def _write_usage(model: str, count: int, spent: bool = False, tier: Tier = "paid") -> None:
    """Best effort: an unwritable cache must not stop a run that would otherwise work."""
    with contextlib.suppress(OSError):
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        _state_path("usage", model, tier).write_text(
            json.dumps({"day": reset_day(), "count": count, **({"spent": True} if spent else {})})
        )


def record_request(model: str, tier: Tier = "paid") -> None:
    """Count one request against the day's budget; refuse once the budget is spent.

    A model with no stored limit is not counted: pacing already refuses it.
    """
    if model not in _table_for(tier):
        return
    if remaining_today(model, tier=tier) <= 0:
        raise LimitError(
            f"The daily budget of {model} ({tier} tier) is used: {used_today(model, tier)} of "
            f"{daily_budget(model, tier=tier)} requests today (90% of its daily limit, or Gemini "
            "said the limit is spent). It resets at midnight Pacific time."
        )
    _write_usage(model, used_today(model, tier) + 1, tier=tier)


def mark_spent(model: str, tier: Tier = "paid") -> None:
    """Remember that Gemini itself reported the daily limit spent on `tier`."""
    table = _table_for(tier)
    if model in table:
        _write_usage(model, max(used_today(model, tier), table[model][2]), spent=True, tier=tier)


def seed_usage(model: str, count: int, tier: Tier = "paid") -> None:
    """Set today's count from the AI Studio dashboard, when this machine missed some requests."""
    _write_usage(model, count, tier=tier)


def classify_429(error: HTTPError) -> RateLimitInfo:
    """Parse a 429 RESOURCE_EXHAUSTED error into retry delay, daily exhaustion flag, and message."""
    delay = 65.0
    retry_after = error.headers.get("Retry-After", "") if error.headers else ""
    if retry_after.isascii() and retry_after.isdecimal():
        delay = max(delay, int(retry_after) + 2)
    message = str(error.reason or "Too Many Requests")
    quota_ids: list[str] = []
    try:
        with error:
            payload = json.load(error)
        err_obj = payload.get("error", {}) if isinstance(payload, dict) else {}
        if isinstance(err_obj.get("message"), str) and err_obj["message"].strip():
            message = err_obj["message"].strip()
        details = err_obj.get("details")
        if isinstance(details, list):
            for detail in details:
                if not isinstance(detail, dict):
                    continue
                hint = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)s", str(detail.get("retryDelay", "")))
                if hint:
                    delay = max(delay, float(hint[1]) + 2)
                if isinstance(detail.get("quotaId"), str):
                    quota_ids.append(detail["quotaId"])
                violations = detail.get("violations")
                if isinstance(violations, list):
                    for violation in violations:
                        if isinstance(violation, dict) and isinstance(
                            violation.get("quotaId"), str
                        ):
                            quota_ids.append(violation["quotaId"])
    except (OSError, ValueError, KeyError, TypeError) as _error:
        pass
    haystack = " ".join([message, *quota_ids]).lower()
    is_daily = delay > MAX_RETRY_WAIT_SECONDS or any(token in haystack for token in _DAILY_TOKENS)
    kind = "daily RPD/TPD quota exhausted" if is_daily else "per-minute rate limit"
    quota_suffix = f" [quotaId: {', '.join(quota_ids)}]" if quota_ids else ""
    return RateLimitInfo(
        retry_seconds=delay,
        is_daily_or_exhausted=is_daily,
        summary=f"Gemini 429 ({kind}){quota_suffix}: {message}",
    )


def _mode_discount(mode: Literal["standard", "flex", "batch"]) -> float:
    return 0.5 if mode in ("flex", "batch") else 1.0


def estimate_tts_usd(
    texts: list[str],
    model: str,
    *,
    tier: Tier,
    mode: Literal["standard", "flex", "batch"],
    today: datetime.date | None = None,
) -> float:
    """Estimate Paid USD cost for synthesizing `texts` (`0.0` on Free tier)."""
    if tier == "free":
        return 0.0
    active_day = today or datetime.date.today()
    table = _TTS_PRICES_2027 if active_day >= PRICE_DOUBLING_DATE else _TTS_PRICES_2026
    in_price, out_price = table.get(model, table["gemini-3.8-flash-tts"])
    input_tokens = sum(max(1, len(text) // 4) for text in texts)
    audio_seconds = sum(max(1.5, len(text) / 12.0) for text in texts)
    audio_tokens = audio_seconds * 25.0
    total = (input_tokens * in_price + audio_tokens * out_price) / 1_000_000.0
    return total * _mode_discount(mode)


def estimate_stt_usd(
    total_audio_seconds: float,
    clip_count: int,
    model: str,
    *,
    tier: Tier,
    mode: Literal["standard", "flex", "batch"],
    today: datetime.date | None = None,
) -> float:
    """Estimate Paid USD cost for transcribing `clip_count` clips (`0.0` on Free tier)."""
    if tier == "free":
        return 0.0
    active_day = today or datetime.date.today()
    table = _STT_PRICES_2027 if active_day >= PRICE_DOUBLING_DATE else _STT_PRICES_2026
    in_price, out_price = table.get(model, table["gemini-3.8-flash"])
    tokens_per_sec = 25.0 if model == "gemini-transcribe-1" else 32.0
    input_tokens = max(0.0, total_audio_seconds) * tokens_per_sec
    output_tokens = max(0, clip_count) * 25.0
    total = (input_tokens * in_price + output_tokens * out_price) / 1_000_000.0
    return total * _mode_discount(mode)


def estimate_image_usd(
    image_sizes: list[str],
    model: str,
    *,
    mode: Literal["standard", "batch"],
) -> float:
    """Estimate Paid USD cost for generating images of `image_sizes` with `model`."""
    sizes = _IMAGE_PRICES.get(model, _IMAGE_PRICES["gemini-nano-banana-3"])
    default_price = sizes.get("1K", max(sizes.values()))
    total = sum(sizes.get(size, default_price) for size in image_sizes)
    return total * _mode_discount(mode)


def resolve_max_budget(explicit: float | None = None) -> float | None:
    """Return the validated max USD budget from CLI or GEMINI_MAX_BUDGET_USD, or None."""
    value = explicit
    if value is None:
        raw = os.environ.get(MAX_BUDGET_ENV, "").strip()
        if not raw:
            return None
        try:
            value = float(raw)
        except ValueError as error:
            raise LimitError(
                f"{MAX_BUDGET_ENV}={raw!r} is not a valid USD number (e.g. 1.50)"
            ) from error
    if not math.isfinite(value) or value < 0:
        raise LimitError(f"Max budget must be a non-negative finite USD amount, got {value!r}")
    return value


class BudgetTracker:
    """Enforce a per-job max USD budget across Free ($0) and Paid Gemini calls."""

    def __init__(self, max_budget_usd: float | None) -> None:
        self.max_budget_usd = resolve_max_budget(max_budget_usd)
        self.spent_usd = 0.0
        self.free_requests = 0
        self.paid_requests = 0

    def reserve(self, estimated_usd: float, *, tier: Tier, description: str) -> None:
        """Record a Free ($0) call or verify/reserve Paid spend against `max_budget_usd`."""
        if tier == "free":
            self.free_requests += 1
            return
        if self.max_budget_usd is None:
            raise BudgetRequiredError(
                f"Refusing Paid Gemini call ({description}, est. ${estimated_usd:.4f}) without "
                f"a budget cap. Pass --max-budget-usd <USD> (or set {MAX_BUDGET_ENV}; use 0 for "
                "Free tier only)."
            )
        projected = self.spent_usd + estimated_usd
        if projected > self.max_budget_usd + 1e-9:
            raise BudgetExceededError(
                f"Refusing Paid Gemini call ({description}): projected spend ${projected:.4f} "
                f"exceeds max budget ${self.max_budget_usd:.4f}."
            )
        self.spent_usd = projected
        self.paid_requests += 1

    def upgrade_reserve(self, additional_usd: float, *, description: str) -> None:
        """Reserve incremental Paid spend when an already-counted call upgrades (e.g. Flex -> Standard)."""
        if additional_usd <= 0:
            return
        if self.max_budget_usd is None:
            raise BudgetRequiredError(
                f"Refusing Paid Gemini upgrade ({description}, +${additional_usd:.4f}) without "
                f"a budget cap. Pass --max-budget-usd <USD> (or set {MAX_BUDGET_ENV})."
            )
        projected = self.spent_usd + additional_usd
        if projected > self.max_budget_usd + 1e-9:
            raise BudgetExceededError(
                f"Refusing Paid Gemini upgrade ({description}): projected spend ${projected:.4f} "
                f"exceeds max budget ${self.max_budget_usd:.4f}."
            )
        self.spent_usd = projected

    def refund(self, estimated_usd: float, *, tier: Tier, count_request: bool = True) -> None:
        """Roll back a reserved Paid estimate when a call fails before running."""
        if tier == "paid":
            self.spent_usd = max(0.0, self.spent_usd - estimated_usd)
            if count_request:
                self.paid_requests = max(0, self.paid_requests - 1)


def wait_for_slot(
    model: str, interval_seconds: float, next_start: float, tier: Tier = "paid"
) -> float:
    """Sleep until the model's next request slot on `tier`, shared with other runs.

    The shared slot is kept in a locked file in wall-clock seconds, so a run started right after
    another waits for it. It is best effort, and one wait never exceeds a minute or the interval.
    """
    cap = max(interval_seconds, 60.0)
    delay = next_start - time.monotonic()
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with _state_path("pace", model, tier).open("a+") as slot_file:
            if sys.platform == "win32":
                import msvcrt

                slot_file.seek(0)
                msvcrt.locking(slot_file.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(slot_file, fcntl.LOCK_EX)
            slot_file.seek(0)
            with contextlib.suppress(ValueError, OverflowError):
                delay = max(delay, float(slot_file.read() or 0) - time.time())
            delay = min(delay, cap)
            if delay > 0:
                time.sleep(delay)
            slot_file.seek(0)
            slot_file.truncate()
            slot_file.write(str(time.time() + interval_seconds))
    except OSError:
        delay = min(delay, cap)
        if delay > 0:
            time.sleep(delay)
    return time.monotonic() + interval_seconds
