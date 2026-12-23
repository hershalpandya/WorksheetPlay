"""Direct unit tests for the Gemini speech adapter (gemini_speech.py)."""

import ast
import base64
import io
import json
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import gemini_speech  # noqa: E402
import languages  # noqa: E402
from gemini_limits import (  # noqa: E402
    BudgetExceededError,
    BudgetTracker,
    estimate_stt_usd,
    estimate_tts_usd,
)
from language_packs import SpeechLanguage  # noqa: E402
from release import ReleaseError  # noqa: E402
from speech_engine import Heard  # noqa: E402

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)
FR = languages.speech_for_app("petits-pas")
NL = languages.speech_for_app("kleine-stapjes")


class RequestPacingTest(unittest.TestCase):
    def test_script_parses_with_android_build_python(self) -> None:
        # The build's Python 3.13 runs read_aloud.py and the gemini modules it imports.
        for name in ("read_aloud.py", "speech_engine.py", "gemini_speech.py", "gemini_batch.py"):
            script = SCRIPTS / name
            ast.parse(script.read_text(), filename=str(script), feature_version=(3, 13))

    def test_a_wait_of_hours_stops_instead_of_sleeping(self) -> None:
        with patch("gemini_speech.time.sleep") as sleep, self.assertRaises(ReleaseError):
            gemini_speech.wait_to_retry(57_000)
        sleep.assert_not_called()

    def test_rate_must_be_positive(self) -> None:
        with self.assertRaises(ReleaseError):
            gemini_speech.set_rpm(0)

    def test_honors_longer_server_retry_delay(self) -> None:
        headers = Message()
        headers["Retry-After"] = "70"
        response = io.BytesIO(b'{"error":{"details":[{"retryDelay":"90.5s"}]}}')
        with HTTPError("https://example.invalid", 429, "Rate limit", headers, response) as error:
            self.assertEqual(92.5, gemini_speech.retry_delay(error))


class GeminiSpeechAdapterTest(unittest.TestCase):
    def test_a_batch_row_carries_only_the_text_and_language(self) -> None:
        request = gemini_speech.speech_request("Bravo\u202f!", FR)
        self.assertEqual(request["contents"], [{"parts": [{"text": "Bravo\u202f!"}]}])
        self.assertEqual(request["generationConfig"]["speechConfig"]["languageCode"], "fr-FR")
        self.assertNotIn("systemInstruction", request)

    def test_gemini_request_builders_include_language_and_thinking_config(self) -> None:
        live_body = gemini_speech.interaction_body(
            "Elles", gemini_speech.DEFAULT_MODEL, "standard", FR
        )
        self.assertEqual(
            [{"voice": "Kore", "language": "fr-FR"}],
            live_body["generation_config"]["speech_config"],
        )
        batch_body = gemini_speech.speech_request("want", NL)
        self.assertEqual("nl-NL", batch_body["generationConfig"]["speechConfig"]["languageCode"])

        with tempfile.TemporaryDirectory() as directory:
            clip = Path(directory) / "a.mp3"
            clip.write_bytes(MP3_FRAME)
            req_lite = gemini_speech.transcribe_request([clip], FR, model="gemini-3.5-flash-lite")
            self.assertEqual(
                {"thinkingLevel": "minimal"}, req_lite["generationConfig"]["thinkingConfig"]
            )
            req_flash = gemini_speech.transcribe_request([clip], FR, model="gemini-3.8-flash")
            self.assertEqual({"thinkingBudget": 0}, req_flash["generationConfig"]["thinkingConfig"])
            req_v1 = gemini_speech.transcribe_request([clip], FR, model="gemini-transcribe-1")
            self.assertEqual(
                ["fr-FR"], req_v1["generationConfig"]["audioTranscriptionConfig"]["languageCodes"]
            )
            req_v1_auto = gemini_speech.transcribe_request(
                [clip], None, model="gemini-transcribe-1"
            )
            self.assertEqual(
                [], req_v1_auto["generationConfig"]["audioTranscriptionConfig"]["languageCodes"]
            )
            parsed = gemini_speech.parse_transcribe_v1_response(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": "elle",
                                        "audioTranscription": {
                                            "text": "elle",
                                            "languageCode": "fr",
                                        },
                                    }
                                ]
                            }
                        }
                    ]
                }
            )
            self.assertEqual(Heard(text="elle", language="fr"), parsed)

    def test_batch_row_helpers_handle_dedicated_and_flash_models(self) -> None:
        self.assertEqual(
            1, gemini_speech.batch_group_size(gemini_speech.TRANSCRIBE_DEDICATED_MODEL)
        )
        self.assertEqual(
            gemini_speech.TRANSCRIBE_GROUP,
            gemini_speech.batch_group_size(gemini_speech.TRANSCRIBE_MODEL),
        )
        v1_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": "elle",
                                "audioTranscription": {"text": "elle", "languageCode": "fr"},
                            }
                        ]
                    }
                }
            ]
        }
        self.assertEqual(
            ["elle"],
            gemini_speech.parse_batch_transcript_row(
                gemini_speech.TRANSCRIBE_DEDICATED_MODEL, "r1", v1_response, 1
            ),
        )
        self.assertEqual(
            Heard(text="elle", language="fr"),
            gemini_speech.parse_batch_language_check_row(
                gemini_speech.TRANSCRIBE_DEDICATED_MODEL, v1_response
            ),
        )

    def test_tts_uses_free_tier_before_paid_flex(self) -> None:
        calls: list[tuple[str, str, str, str]] = []

        def fake_synth(
            text: str,
            key: str,
            model: str = gemini_speech.DEFAULT_MODEL,
            *,
            language: SpeechLanguage,
            tier: str = "paid",
            service_tier: str = "standard",
        ) -> bytes:
            del text, language
            calls.append((tier, key, model, service_tier))
            if tier == "free" and model == gemini_speech.DEFAULT_MODEL:
                raise gemini_speech.DailyLimitSpent("free lite spent")
            return b"wav"

        free_remaining = {
            ("free", gemini_speech.DEFAULT_MODEL): 1,
            ("free", gemini_speech.FLASH_MODEL): 0,
            ("paid", gemini_speech.DEFAULT_MODEL): 10,
            ("paid", gemini_speech.FLASH_MODEL): 10,
        }

        with (
            patch.object(gemini_speech, "synthesize", side_effect=fake_synth),
            patch.object(
                gemini_speech,
                "remaining_today",
                side_effect=lambda m, tier="paid": free_remaining[(tier, m)],
            ),
            patch.object(
                gemini_speech,
                "mark_spent",
                side_effect=lambda m, tier="paid": free_remaining.__setitem__((tier, m), 0),
            ),
            patch.object(gemini_speech, "wav_seconds", return_value=1.0),
        ):
            pieces = gemini_speech.synthesize_group(
                ["Bonjour."],
                [("free", "free-k"), ("paid", "paid-k")],
                gemini_speech.TTS_CHAIN,
                language=FR,
                service_tier="flex",
            )
        self.assertEqual([(b"wav", gemini_speech.DEFAULT_MODEL)], pieces)
        self.assertEqual(
            [
                ("free", "free-k", gemini_speech.DEFAULT_MODEL, "standard"),
                ("paid", "paid-k", gemini_speech.DEFAULT_MODEL, "flex"),
            ],
            calls,
        )

    def test_flex_service_tier_is_added_only_when_requested(self) -> None:
        self.assertEqual(
            "flex",
            gemini_speech.interaction_body("Bonjour", gemini_speech.DEFAULT_MODEL, "flex", FR)[
                "service_tier"
            ],
        )
        self.assertNotIn(
            "service_tier",
            gemini_speech.interaction_body("Bonjour", gemini_speech.DEFAULT_MODEL, "standard", FR),
        )
        with tempfile.TemporaryDirectory() as directory:
            clip = Path(directory) / "a.mp3"
            clip.write_bytes(MP3_FRAME)
            self.assertEqual(
                "flex",
                gemini_speech.transcribe_request([clip], FR, service_tier="flex")["serviceTier"],
            )
            self.assertNotIn(
                "serviceTier",
                gemini_speech.transcribe_request([clip], FR, service_tier="standard"),
            )

    def test_flex_503_retries_with_backoff_then_falls_back_to_standard(self) -> None:
        with patch("gemini_speech.time.sleep") as sleep:
            self.assertEqual("flex", gemini_speech._handle_flex_503(0, "flex", "test"))
            self.assertEqual("standard", gemini_speech._handle_flex_503(3, "flex", "test"))
            self.assertIsNone(gemini_speech._handle_flex_503(4, "flex", "test"))
            self.assertIsNone(gemini_speech._handle_flex_503(0, "standard", "test"))
        sleep.assert_called_once_with(5)

    def test_synthesize_flex_503_upgrades_budget_and_preserves_style(self) -> None:
        audio_b64 = base64.b64encode(b"wav-bytes").decode("ascii")
        success_payload = json.dumps({"steps": [{"content": [{"data": audio_b64}]}]}).encode()
        seen_bodies: list[dict[str, Any]] = []

        def fake_urlopen(req: Any, timeout: int = 0) -> Any:
            del timeout
            body = json.loads(req.data.decode("utf-8"))
            seen_bodies.append(body)
            if len(seen_bodies) == 1:
                raise HTTPError("https://example.invalid", 503, "Busy", Message(), io.BytesIO())
            return io.BytesIO(success_payload)

        budget = BudgetTracker(1.0)
        with (
            patch.object(gemini_speech, "pace_request"),
            patch.object(gemini_speech, "_handle_flex_503", side_effect=["standard"]),
            patch.object(gemini_speech, "urlopen", side_effect=fake_urlopen),
            patch("sys.stderr", new_callable=io.StringIO),
        ):
            result, used_model = gemini_speech._synthesize_with_failover(
                "Bonjour !",
                [("paid", "paid-k")],
                (gemini_speech.DEFAULT_MODEL,),
                "flex",
                budget,
                language=FR,
            )
        self.assertEqual(b"wav-bytes", result)
        self.assertEqual(gemini_speech.DEFAULT_MODEL, used_model)
        self.assertEqual("flex", seen_bodies[0].get("service_tier"))
        self.assertNotIn("service_tier", seen_bodies[1])
        content0 = seen_bodies[1]["input"][0]["content"][0]
        self.assertEqual(FR.style, content0["annotations"][0]["style"])
        std_cost = estimate_tts_usd(
            ["Bonjour !"], gemini_speech.DEFAULT_MODEL, tier="paid", mode="standard"
        )
        self.assertEqual(1, budget.paid_requests)
        self.assertAlmostEqual(std_cost, budget.spent_usd)

    def test_flex_503_budget_exceeded_and_daily_429_refunds_upgrade(self) -> None:
        flex_cost = estimate_tts_usd(
            ["Bonjour !"], gemini_speech.DEFAULT_MODEL, tier="paid", mode="flex"
        )
        tight_budget = BudgetTracker(flex_cost + 1e-7)

        def fail_503(req: Any, timeout: int = 0) -> Any:
            del req, timeout
            raise HTTPError("https://example.invalid", 503, "Busy", Message(), io.BytesIO())

        with (
            patch.object(gemini_speech, "pace_request"),
            patch.object(gemini_speech, "_handle_flex_503", return_value="standard"),
            patch.object(gemini_speech, "urlopen", side_effect=fail_503),
            self.assertRaises(BudgetExceededError),
        ):
            gemini_speech._synthesize_with_failover(
                "Bonjour !",
                [("paid", "paid-k")],
                (gemini_speech.DEFAULT_MODEL,),
                "flex",
                tight_budget,
                language=FR,
            )

        with tempfile.TemporaryDirectory() as directory:
            clip = Path(directory) / "a.mp3"
            clip.write_bytes(MP3_FRAME * 10)
            budget = BudgetTracker(1.0)
            stt_flex = estimate_stt_usd(
                1.0, 1, gemini_speech.TRANSCRIBE_MODEL, tier="paid", mode="flex"
            )
            stt_std = estimate_stt_usd(
                1.0, 1, gemini_speech.TRANSCRIBE_MODEL, tier="paid", mode="standard"
            )
            extra = stt_std - stt_flex
            budget.reserve(stt_flex, tier="paid", description="STT flex")
            seen_service_tiers: list[object] = []

            def fake_stt_urlopen(req: Any, timeout: int = 0) -> Any:
                del timeout
                body = json.loads(req.data.decode("utf-8"))
                seen_service_tiers.append(body.get("serviceTier"))
                if len(seen_service_tiers) == 1:
                    raise HTTPError("https://example.invalid", 503, "Busy", Message(), io.BytesIO())
                daily = io.BytesIO(
                    b'{"error":{"message":"Quota exceeded for quota metric PerDay"}}'
                )
                raise HTTPError("https://example.invalid", 429, "Quota", Message(), daily)

            with (
                patch.object(gemini_speech, "pace_request"),
                patch.object(gemini_speech, "mark_spent"),
                patch.object(gemini_speech, "_handle_flex_503", return_value="standard"),
                patch.object(gemini_speech, "urlopen", side_effect=fake_stt_urlopen),
                self.assertRaises(gemini_speech.DailyLimitSpent),
            ):
                gemini_speech.transcribe_group(
                    [clip],
                    FR,
                    gemini_speech.TRANSCRIBE_MODEL,
                    "paid-k",
                    tier="paid",
                    service_tier="flex",
                    budget=budget,
                    extra_standard_usd=extra,
                )
            self.assertEqual(["flex", None], seen_service_tiers)
            self.assertAlmostEqual(stt_flex, budget.spent_usd)
            self.assertEqual(1, budget.paid_requests)


if __name__ == "__main__":
    unittest.main()
