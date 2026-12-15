"""Tests for scripts/gemini_limits.py: stored limits, the daily budget and the shared pace."""

import ast
import datetime
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from uuid import uuid4
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import gemini_limits as limits  # noqa: E402

TTS = "gemini-3.8-flash-tts"
LITE = "gemini-3.8-flash-lite-tts"


class GeminiCredentialsTest(unittest.TestCase):
    def read_terminal_key(
        self, key: str = "", *, free_key: str = "", code: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        snippet = code or "from gemini_credentials import api_key; print(api_key())"
        return subprocess.run(
            [sys.executable, "-c", snippet],
            cwd=scripts,
            env={
                **os.environ,
                "GEMINI_API_KEY": key,
                "GEMINI_FREE_API_KEY": free_key,
                "GEMINI_KEYCHAIN_ITEM": f"AppForKids missing key {uuid4()}",
                "GEMINI_FREE_KEYCHAIN_ITEM": f"AppForKids missing free key {uuid4()}",
            },
            text=True,
            capture_output=True,
        )

    def test_terminal_key_takes_precedence_over_the_keychain(self) -> None:
        result = self.read_terminal_key(" sample-key ")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "sample-key")

    def test_missing_key_gets_platform_setup_instructions(self) -> None:
        result = self.read_terminal_key()
        self.assertNotEqual(result.returncode, 0)
        expected = "GEMINI_KEYCHAIN_ITEM" if sys.platform == "darwin" else "GEMINI_API_KEY"
        self.assertIn(expected, result.stderr)

    def test_free_tier_key_comes_before_paid_key_when_allowed(self) -> None:
        code = (
            "import json; from gemini_credentials import available_keys; "
            "print(json.dumps(available_keys(allow_free=True)))"
        )
        both = self.read_terminal_key("paid-k", free_key="free-k", code=code)
        self.assertEqual(both.returncode, 0, both.stderr)
        self.assertEqual([["free", "free-k"], ["paid", "paid-k"]], json.loads(both.stdout))

        paid_only = self.read_terminal_key("paid-k", code=code)
        self.assertEqual(paid_only.returncode, 0, paid_only.stderr)
        self.assertEqual([["paid", "paid-k"]], json.loads(paid_only.stdout))

        free_only = self.read_terminal_key("", free_key="free-k", code=code)
        self.assertEqual(free_only.returncode, 0, free_only.stderr)
        self.assertEqual([["free", "free-k"]], json.loads(free_only.stdout))

        no_free = self.read_terminal_key(
            "paid-k",
            free_key="free-k",
            code=(
                "import json; from gemini_credentials import available_keys; "
                "print(json.dumps(available_keys(allow_free=False)))"
            ),
        )
        self.assertEqual(no_free.returncode, 0, no_free.stderr)
        self.assertEqual([["paid", "paid-k"]], json.loads(no_free.stdout))

    def test_identical_free_and_paid_keys_collapse_to_paid_with_warning(self) -> None:
        code = (
            "import json; from gemini_credentials import available_keys; "
            "print(json.dumps(available_keys(allow_free=True)))"
        )
        result = self.read_terminal_key("same-key", free_key="same-key", code=code)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([["paid", "same-key"]], json.loads(result.stdout))
        self.assertIn("same API key", result.stderr)


class AndroidBuildPythonTest(unittest.TestCase):
    def test_scripts_the_build_runs_parse_with_the_build_python(self) -> None:
        # `ruff format` writes the Python 3.14 form `except A, B:`, which the build's python3 rejects.
        for name in (
            "gemini_credentials.py",
            "gemini_limits.py",
            "speech_engine.py",
            "gemini_speech.py",
            "read_aloud.py",
            "game_art.py",
        ):
            path = Path(__file__).resolve().parents[1] / "scripts" / name
            ast.parse(path.read_text(), filename=str(path), feature_version=(3, 13))


class StoredLimitsTest(unittest.TestCase):
    def test_default_rate_is_60_percent_of_the_stored_limit(self) -> None:
        today = limits.LIMITS_READ_ON
        self.assertEqual(6, limits.default_rpm(TTS, today))
        self.assertEqual(6, limits.default_rpm(LITE, today))
        self.assertEqual(600, limits.default_rpm("gemini-3.8-flash", today))

    def test_stale_limits_warn_without_blocking_and_unknown_model_fails(self) -> None:
        edge = limits.LIMITS_READ_ON + datetime.timedelta(days=limits.LIMITS_MAX_AGE_DAYS)
        self.assertEqual(6, limits.default_rpm(TTS, edge))
        err = io.StringIO()
        with (
            patch.object(limits, "_warned_stale", set()),
            patch("sys.stderr", err),
        ):
            self.assertEqual(6, limits.default_rpm(TTS, edge + datetime.timedelta(days=1)))
        self.assertIn("days old", err.getvalue())
        with self.assertRaisesRegex(limits.LimitError, "No stored rate limit"):
            limits.default_rpm("gemini-9-unknown")

    def test_the_day_resets_at_midnight_pacific_time(self) -> None:
        zone = ZoneInfo(limits.RESET_ZONE)
        before = datetime.datetime(2026, 12, 2, 23, 59, tzinfo=zone)
        after = datetime.datetime(2026, 12, 3, 0, 1, tzinfo=zone)
        self.assertEqual("2026-12-02", limits.reset_day(before))
        self.assertEqual("2026-12-03", limits.reset_day(after))
        self.assertEqual(
            "2026-12-03",
            limits.reset_day(before.astimezone(datetime.UTC) + datetime.timedelta(hours=1)),
        )


class BudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patcher = patch.object(limits, "STATE_DIR", Path(directory.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_requests_are_counted_up_to_90_percent_of_the_daily_limit(self) -> None:
        self.assertEqual(90, limits.daily_budget(TTS, limits.LIMITS_READ_ON))
        limits.seed_usage(TTS, 89)
        with patch.object(limits, "LIMITS_READ_ON", datetime.date.today()):
            limits.record_request(TTS)
            self.assertEqual(90, limits.used_today(TTS))
            with self.assertRaisesRegex(limits.LimitError, "daily budget"):
                limits.record_request(TTS)
            self.assertEqual(0, limits.remaining_today(TTS))

    def test_a_limit_gemini_reported_spent_blocks_the_rest_of_the_day(self) -> None:
        with patch.object(limits, "LIMITS_READ_ON", datetime.date.today()):
            limits.mark_spent(LITE)
            self.assertEqual(0, limits.remaining_today(LITE))
            with self.assertRaises(limits.LimitError):
                limits.record_request(LITE)
            self.assertGreater(limits.remaining_today(TTS), 0)

    def test_yesterdays_count_does_not_carry_over(self) -> None:
        path = limits.STATE_DIR / f"gemini-usage-{TTS}"
        path.write_text(json.dumps({"day": "2020-01-01", "count": 99, "spent": True}))
        self.assertEqual(0, limits.used_today(TTS))

    def test_a_model_without_a_stored_limit_is_not_counted(self) -> None:
        limits.record_request("gemini-9-unknown")
        self.assertEqual(0, limits.used_today("gemini-9-unknown"))

    def test_free_and_paid_tiers_keep_separate_budgets_and_skip_unsupported_free_models(
        self,
    ) -> None:
        self.assertTrue(limits.supports_free_tier(LITE))
        self.assertTrue(limits.supports_free_tier("gemini-3.5-flash-lite"))
        self.assertFalse(limits.supports_free_tier("gemini-nano-banana-3"))
        self.assertEqual(0, limits.remaining_today("gemini-nano-banana-3", tier="free"))
        with self.assertRaisesRegex(limits.LimitError, "not available on the Gemini Free tier"):
            limits.known_limits("gemini-nano-banana-3", limits.LIMITS_READ_ON, tier="free")
        self.assertEqual(
            limits.FREE_GEMINI_LIMITS[LITE],
            limits.known_limits(LITE, limits.LIMITS_READ_ON, tier="free"),
        )
        with patch.object(limits, "LIMITS_READ_ON", datetime.date.today()):
            paid_before = limits.remaining_today(LITE, tier="paid")
            free_before = limits.remaining_today(LITE, tier="free")
            self.assertGreater(free_before, 0)
            limits.mark_spent(LITE, tier="free")
            self.assertEqual(0, limits.remaining_today(LITE, tier="free"))
            self.assertEqual(paid_before, limits.remaining_today(LITE, tier="paid"))


class SharedPaceTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patcher = patch.object(limits, "STATE_DIR", Path(directory.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_new_run_waits_for_the_previous_runs_slot(self) -> None:
        slot = limits.STATE_DIR / f"gemini-pace-{TTS}"
        slot.write_text("1040")
        with (
            patch("gemini_limits.time.monotonic", return_value=1000),
            patch("gemini_limits.time.time", return_value=1000),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            self.assertEqual(1010, limits.wait_for_slot(TTS, 10, 0))
        sleep.assert_called_once_with(40)
        self.assertEqual("1010", slot.read_text())

    def test_one_wait_never_exceeds_a_minute(self) -> None:
        slot = limits.STATE_DIR / f"gemini-pace-{TTS}"
        slot.write_text(str(10**9))  # a slot far in the future, left by a run at --rpm 0.001
        with (
            patch("gemini_limits.time.monotonic", return_value=0),
            patch("gemini_limits.time.time", return_value=1000),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            limits.wait_for_slot(TTS, 10, 0)
        sleep.assert_called_once_with(60)

    def test_a_garbage_slot_file_is_ignored(self) -> None:
        (limits.STATE_DIR / f"gemini-pace-{TTS}").write_text("not a number")
        with (
            patch("gemini_limits.time.monotonic", return_value=0),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            limits.wait_for_slot(TTS, 10, 0)
        sleep.assert_not_called()

    def test_an_unwritable_cache_does_not_stop_a_run(self) -> None:
        with (
            patch.object(limits, "STATE_DIR", Path("/proc/not-writable/appforkids")),
            patch("gemini_limits.time.monotonic", return_value=5),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            self.assertEqual(15, limits.wait_for_slot(TTS, 10, 0))
        sleep.assert_not_called()

    def test_free_and_paid_tier_slots_do_not_block_each_other(self) -> None:
        (limits.STATE_DIR / f"gemini-pace-{TTS}").write_text("1050")
        with (
            patch("gemini_limits.time.monotonic", return_value=1000),
            patch("gemini_limits.time.time", return_value=1000),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            limits.wait_for_slot(TTS, 20, 0, tier="free")
        sleep.assert_not_called()
        self.assertEqual("1020", (limits.STATE_DIR / f"gemini-pace-free-{TTS}").read_text())


class Classify429AndBudgetTest(unittest.TestCase):
    def _http_429(self, body: dict[str, object], retry_after: str = "") -> HTTPError:
        headers = Message()
        if retry_after:
            headers["Retry-After"] = retry_after
        return HTTPError(
            "https://example.invalid",
            429,
            "Too Many Requests",
            headers,
            io.BytesIO(json.dumps(body).encode()),
        )

    def test_classify_429_distinguishes_daily_rpd_tpd_limit0_from_rpm(self) -> None:
        rpd = self._http_429(
            {
                "error": {
                    "message": "Quota exceeded for RequestsPerDay.",
                    "details": [
                        {"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel"}]},
                        {"retryDelay": "45s"},
                    ],
                }
            }
        )
        info_rpd = limits.classify_429(rpd)
        self.assertTrue(info_rpd.is_daily_or_exhausted)
        self.assertIn("daily RPD/TPD quota exhausted", info_rpd.summary)
        self.assertIn("GenerateRequestsPerDayPerProjectPerModel", info_rpd.summary)

        tpd = self._http_429(
            {
                "error": {
                    "message": "Token quota exhausted.",
                    "details": [{"violations": [{"quotaId": "TokensPerDayPerProject"}]}],
                }
            }
        )
        self.assertTrue(limits.classify_429(tpd).is_daily_or_exhausted)

        limit0 = self._http_429({"error": {"message": "Quota exceeded, limit: 0 for this tier."}})
        self.assertTrue(limits.classify_429(limit0).is_daily_or_exhausted)

        rpm = self._http_429(
            {
                "error": {
                    "message": "Rate limit exceeded per minute.",
                    "details": [
                        {"violations": [{"quotaId": "GenerateRequestsPerMinutePerProject"}]},
                        {"retryDelay": "70s"},
                    ],
                }
            }
        )
        info_rpm = limits.classify_429(rpm)
        self.assertFalse(info_rpm.is_daily_or_exhausted)
        self.assertEqual(72.0, info_rpm.retry_seconds)
        self.assertIn("per-minute rate limit", info_rpm.summary)

    def test_budget_tracker_requires_cap_for_paid_and_allows_free_at_zero(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(limits.MAX_BUDGET_ENV, None)
            none_budget = limits.BudgetTracker(None)
            none_budget.reserve(0.0, tier="free", description="TTS free")
            self.assertEqual(1, none_budget.free_requests)
            with self.assertRaises(limits.BudgetRequiredError):
                none_budget.reserve(0.01, tier="paid", description="TTS paid")

            zero_budget = limits.BudgetTracker(0.0)
            zero_budget.reserve(0.0, tier="free", description="STT free")
            with self.assertRaises(limits.BudgetExceededError):
                zero_budget.reserve(0.001, tier="paid", description="STT paid")

            capped = limits.BudgetTracker(0.05)
            capped.reserve(0.03, tier="paid", description="first")
            capped.refund(0.03, tier="paid")
            capped.reserve(0.03, tier="paid", description="retry")
            capped.upgrade_reserve(0.02, description="upgrade")
            self.assertEqual(1, capped.paid_requests)
            self.assertAlmostEqual(0.05, capped.spent_usd)
            with self.assertRaises(limits.BudgetExceededError):
                capped.upgrade_reserve(0.001, description="too steep")
            capped.refund(0.02, tier="paid", count_request=False)
            self.assertEqual(1, capped.paid_requests)
            with self.assertRaises(limits.BudgetExceededError):
                capped.reserve(0.03, tier="paid", description="second")

    def test_cost_estimators_reflect_free_discount_and_2027_doubling(self) -> None:
        d2026 = datetime.date(2026, 12, 14)
        d2027 = datetime.date(2027, 1, 1)
        self.assertEqual(
            0.0, limits.estimate_tts_usd(["Bonjour"], LITE, tier="free", mode="standard")
        )
        tts_2026 = limits.estimate_tts_usd(
            ["Bonjour"], LITE, tier="paid", mode="standard", today=d2026
        )
        tts_2027 = limits.estimate_tts_usd(
            ["Bonjour"], LITE, tier="paid", mode="standard", today=d2027
        )
        tts_flex = limits.estimate_tts_usd(["Bonjour"], LITE, tier="paid", mode="flex", today=d2026)
        self.assertAlmostEqual(tts_2026 * 2.0, tts_2027)
        self.assertAlmostEqual(tts_2026 * 0.5, tts_flex)

        stt_lite = limits.estimate_stt_usd(
            10.0, 4, "gemini-3.5-flash-lite", tier="paid", mode="batch", today=d2027
        )
        stt_flash = limits.estimate_stt_usd(
            10.0, 4, "gemini-3.8-flash", tier="paid", mode="batch", today=d2027
        )
        self.assertLess(stt_lite, stt_flash)
        self.assertAlmostEqual(
            0.0168 + 0.0252,
            limits.estimate_image_usd(["1K", "2K"], "gemini-nano-banana-3", mode="batch"),
        )


if __name__ == "__main__":
    unittest.main()
