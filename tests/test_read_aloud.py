"""Check the approval gate with files that never enter an APK."""

import ast
import base64
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from email.message import Message
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import gemini_batch  # noqa: E402
import gemini_speech  # noqa: E402
import languages  # noqa: E402
import read_aloud  # noqa: E402
from gemini_limits import (  # noqa: E402
    BudgetExceededError,
    BudgetRequiredError,
    BudgetTracker,
    LimitError,
    estimate_stt_usd,
    estimate_tts_usd,
)
from language_packs import SpeechLanguage  # noqa: E402
from release import ReleaseError, read_json  # noqa: E402
from speech_engine import Heard  # noqa: E402

COMMAND = Path(__file__).resolve().parents[1] / "scripts/read_aloud.py"
MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)
SETTINGS = read_aloud.SETTINGS


def heard_record(audio: bytes, text: str) -> dict[str, str]:
    """A transcripts.json entry for a clip whose bytes are `audio`."""
    return {"text": text, "sha256": hashlib.sha256(audio).hexdigest()}


class ReadAloudApprovalTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.audio = Path(directory.name)
        self.clip = self.audio / "welcome.mp3"
        self.clip.write_bytes(MP3_FRAME * 2)
        self.text = "Bienvenue."
        self.approval = {
            "text": self.text,
            "settings": SETTINGS,
            "by": "Fixture Parent",
            "date": "2026-11-29",
            "sha256": hashlib.sha256(self.clip.read_bytes()).hexdigest(),
            "languageCheck": {
                "engine": "gemini",
                "model": "gemini-3.5-flash-lite",
                "heard": "fr",
                "date": "2026-12-14",
            },
        }
        self.entry = {
            "text": self.text,
            "settings": SETTINGS,
            "approval": self.approval,
        }

    def write_manifest(self, required: dict[str, str]) -> None:
        (self.audio / "manifest.json").write_text(
            json.dumps({"required": required, "clips": {"welcome": self.entry}}),
            encoding="utf-8",
        )

    def run_check(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, COMMAND, "check", "--audio-dir", self.audio],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self, message: str) -> None:
        result = self.run_check()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertRegex(result.stderr, message)

    def test_approved_exact_text_and_audio_pass(self) -> None:
        self.write_manifest({"welcome": self.text})
        self.assertEqual(0, self.run_check().returncode)

    def test_missing_language_check_is_rejected(self) -> None:
        del self.approval["languageCheck"]
        self.write_manifest({"welcome": self.text})
        self.assert_rejected("missing.*languageCheck")

    def test_approved_flash_recording_passes_with_flash_lite_default(self) -> None:
        flash_settings = {**SETTINGS, "model": read_aloud.FLASH_MODEL}
        self.entry["settings"] = self.approval["settings"] = flash_settings
        self.write_manifest({"welcome": self.text})
        self.assertEqual(0, self.run_check().returncode)

    def test_changing_supported_model_invalidates_approval(self) -> None:
        self.entry["settings"] = {**SETTINGS, "model": read_aloud.FLASH_MODEL}
        self.write_manifest({"welcome": self.text})
        self.assert_rejected("approval does not match")

    def test_changed_text_invalidates_approval(self) -> None:
        self.entry["text"] = "Bonjour."
        self.write_manifest({"welcome": "Bonjour."})
        self.assert_rejected("approval does not match")

    def test_changed_audio_invalidates_approval(self) -> None:
        self.clip.write_bytes(MP3_FRAME * 3)
        self.write_manifest({})
        self.assert_rejected("approval does not match")

    def test_approval_cannot_bundle_a_truncated_recording(self) -> None:
        audio = MP3_FRAME[:-1]
        self.clip.write_bytes(audio)
        self.approval["sha256"] = hashlib.sha256(audio).hexdigest()
        self.write_manifest({})
        self.assert_rejected("truncated MP3 audio")

    def test_a_recording_too_long_for_its_text_cannot_ship(self) -> None:
        # 400 frames of 24 ms: 9.6 s, as when a clip also speaks its style line (#137).
        audio = MP3_FRAME * 400
        self.clip.write_bytes(audio)
        self.approval["sha256"] = hashlib.sha256(audio).hexdigest()
        self.write_manifest({})
        self.assert_rejected("welcome: 9.6 s is too long for its text")

    def test_missing_clip_for_required_text_fails(self) -> None:
        self.write_manifest({"retry": "Réessaie."})
        self.assert_rejected("retry: required text")

    def test_untracked_recording_cannot_ship(self) -> None:
        self.write_manifest({})
        (self.audio / "preview.mp3").write_bytes(b"ID3 preview")
        self.assert_rejected("Unapproved files.*preview.mp3")

    def test_old_voice_settings_are_rejected(self) -> None:
        old = {"voice": "Roxane", "lang": "fr_be", "audioformat": "mp3", "audiobitrate": "48"}
        self.entry["settings"] = self.approval["settings"] = old
        self.write_manifest({})
        self.assert_rejected("unsupported voice settings")

    def test_generation_never_writes_into_the_app_assets(self) -> None:
        texts = self.audio / "texts.json"
        texts.write_text(json.dumps({"welcome": self.text}), encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                COMMAND,
                "generate",
                "--rpm",
                "6",
                texts,
                read_aloud.audio_dir() / "review",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("outside the app's audio assets", result.stderr)
        self.assertFalse((read_aloud.audio_dir() / "review").exists())


class RequestPacingTest(unittest.TestCase):
    def test_script_parses_with_android_build_python(self) -> None:
        # The build's Python 3.13 runs read_aloud.py and the gemini modules it imports.
        for name in ("read_aloud.py", "speech_engine.py", "gemini_speech.py", "gemini_batch.py"):
            script = COMMAND.with_name(name)
            ast.parse(script.read_text(), filename=str(script), feature_version=(3, 13))

    def test_a_wait_of_hours_stops_instead_of_sleeping(self) -> None:
        with patch("gemini_speech.time.sleep") as sleep, self.assertRaises(ReleaseError):
            read_aloud.wait_to_retry(57_000)
        sleep.assert_not_called()

    def test_rate_must_be_positive(self) -> None:
        with self.assertRaises(ReleaseError):
            read_aloud.set_rpm(0)

    def test_honors_longer_server_retry_delay(self) -> None:
        headers = Message()
        headers["Retry-After"] = "70"
        response = io.BytesIO(b'{"error":{"details":[{"retryDelay":"90.5s"}]}}')
        with HTTPError("https://example.invalid", 429, "Rate limit", headers, response) as error:
            self.assertEqual(92.5, read_aloud.retry_delay(error))


class Mp3EncodingTest(unittest.TestCase):
    def wav(self, width: int) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(width)
            output.setframerate(24000)
            output.writeframes(bytes(width * 240))
        return buffer.getvalue()

    def test_wav_is_encoded_at_the_approved_bitrate(self) -> None:
        calls: list[tuple[str, object]] = []

        class Encoder:
            def __getattr__(self, name: str) -> object:
                return lambda value: calls.append((name, value))

            def encode(self, frames: bytes) -> bytes:
                return b"mp3:" + bytes([len(frames) // 240])

            def flush(self) -> bytes:
                return b":end"

        self.assertEqual(b"mp3:\x02:end", read_aloud.encode_mp3(Encoder(), self.wav(2)))
        self.assertIn(("set_bit_rate", 48), calls)
        self.assertIn(("set_in_sample_rate", 24000), calls)
        self.assertIn(("set_channels", 1), calls)

    def test_unexpected_audio_is_refused(self) -> None:
        with self.assertRaisesRegex(ReleaseError, "16-bit"):
            read_aloud.encode_mp3(object(), self.wav(1))
        with self.assertRaisesRegex(ReleaseError, "did not return WAV"):
            read_aloud.encode_mp3(object(), b"<html>busy</html>")


def speech(*parts: tuple[str, float]) -> bytes:
    """A 24 kHz WAV of tone ("say") and silence ("pause") parts, in seconds."""
    rate = 24000
    frames = bytearray()
    for kind, seconds in parts:
        for index in range(int(rate * seconds)):
            value = int(8000 * math.sin(index / 4)) if kind == "say" else 0
            frames += value.to_bytes(2, "little", signed=True)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(bytes(frames))
    return buffer.getvalue()


def seconds(clip: bytes) -> float:
    with wave.open(io.BytesIO(clip)) as source:
        frames: int = source.getnframes()
        rate: int = source.getframerate()
        return frames / rate


class SplitSpeechTest(unittest.TestCase):
    """One call reads several texts; the long pauses between them become the cuts."""

    def test_cuts_at_the_long_pauses_and_keeps_a_short_pause_inside_a_text(self) -> None:
        audio = speech(
            ("pause", 0.2),
            ("say", 0.6),
            ("pause", 1.0),
            ("say", 1.0),
            ("pause", 0.4),  # a comma inside the second text
            ("say", 1.0),
            ("pause", 1.0),
            ("say", 0.5),
            ("pause", 0.3),
        )
        pieces = read_aloud.split_speech(audio, ["Jouer", "Touche un mot, puis l'autre.", "Fin"])
        self.assertEqual(3, len(pieces))
        # Each piece is its speech plus 0.15 s of silence at each end.
        for piece, spoken in zip(pieces, (0.6, 2.4, 0.5), strict=True):
            self.assertAlmostEqual(spoken + 0.3, seconds(piece), delta=0.01)

    def test_refuses_when_a_text_has_no_pause_after_it(self) -> None:
        audio = speech(("say", 1.0), ("pause", 1.0), ("say", 1.0))
        with self.assertRaisesRegex(ReleaseError, "pause between every text"):
            read_aloud.split_speech(audio, ["Un", "Deux", "Trois"])

    def test_refuses_a_piece_whose_length_does_not_fit_its_text(self) -> None:
        audio = speech(("say", 0.3), ("pause", 1.0), ("say", 3.0))
        with self.assertRaisesRegex(ReleaseError, "length of its text"):
            read_aloud.split_speech(audio, ["Une phrase bien plus longue que l'autre.", "Oui"])

    def test_split_speech_handles_carrier_and_short_digit(self) -> None:
        audio = speech(("pause", 0.3), ("say", 1.2), ("pause", 1.0), ("say", 0.55), ("pause", 0.3))
        pieces = read_aloud.split_speech(audio, ["Bonjour, les amis.", "16"])
        self.assertEqual(2, len(pieces))
        for piece, spoken in zip(pieces, (1.2, 0.55), strict=True):
            self.assertAlmostEqual(spoken + 0.3, seconds(piece), delta=0.01)

        bad_cut = speech(("pause", 0.3), ("say", 0.5), ("pause", 1.0), ("say", 1.4), ("pause", 0.3))
        with self.assertRaisesRegex(ReleaseError, "length of its text"):
            read_aloud.split_speech(bad_cut, ["Bonjour, les amis.", "16"])

    def test_a_blank_or_worked_example_is_never_batched(self) -> None:
        texts = ["Un", "Nous … à la mer.", "Deux", "Exemple : a", "Trois", "Quatre"]
        self.assertEqual(
            [["Un"], ["Nous … à la mer."], ["Deux"], ["Exemple : a"], ["Trois", "Quatre"]],
            read_aloud.batches(texts),
        )

    def test_a_batch_that_cannot_be_cut_is_split_and_every_text_keeps_its_audio(self) -> None:
        group = ["a", "b", "c", "d", "e"]
        calls = []

        def split(audio: bytes, texts: list[str]) -> list[bytes]:
            if len(texts) > 2:
                raise ReleaseError("A cut piece does not match the length of its text")
            return [f"{text}!".encode() for text in texts]

        def synthesize(
            text: str,
            key: str,
            model: str,
            *,
            language: SpeechLanguage | None = None,
            tier: str = "paid",
            service_tier: str = "standard",
        ) -> bytes:
            del key, model, language, tier, service_tier
            calls.append(text)
            return text.encode()

        chain = ("gemini-3.8-flash-lite-tts",)
        with (
            patch.object(gemini_speech, "synthesize", synthesize),
            patch.object(gemini_speech, "split_speech", split),
            patch.object(gemini_speech, "remaining_today", return_value=50),
            patch.object(gemini_speech, "wav_seconds", return_value=1.0),
        ):
            pieces = read_aloud.synthesize_group(group, "key", chain)
        # The whole batch, then 2 + 3 texts; the 3 split again: 1 alone, then a pair.
        self.assertEqual([b"a!", b"b!", b"c", b"d!", b"e!"], [piece for piece, _model in pieces])
        self.assertIn("long pause", calls[0])
        self.assertEqual({"gemini-3.8-flash-lite-tts"}, {model for _piece, model in pieces})

    def test_a_lone_text_read_with_extra_words_is_retried_then_refused(self) -> None:
        # A clean reading of « Oui ! » lasts about a second; the spoken style line adds ~8 s.
        lengths = iter([9.0, 1.0, 9.0, 9.0])
        chain = ("gemini-3.8-flash-lite-tts",)
        with (
            patch.object(gemini_speech, "synthesize", return_value=b"wav"),
            patch.object(gemini_speech, "wav_seconds", side_effect=lambda _audio: next(lengths)),
            patch.object(gemini_speech, "remaining_today", return_value=50),
        ):
            self.assertEqual(
                [(b"wav", chain[0])], read_aloud.synthesize_group(["Oui !"], "key", chain)
            )
            with self.assertRaisesRegex(ReleaseError, "more than the text twice"):
                read_aloud.synthesize_group(["Oui !"], "key", chain)

    def test_a_cut_piece_too_long_for_its_text_splits_the_batch(self) -> None:
        calls = []

        def synthesize(
            text: str,
            key: str,
            model: str,
            *,
            language: SpeechLanguage | None = None,
            tier: str = "paid",
            service_tier: str = "standard",
        ) -> bytes:
            del key, model, language, tier, service_tier
            calls.append(text)
            return text.encode()

        chain = ("gemini-3.8-flash-lite-tts",)
        with (
            patch.object(gemini_speech, "synthesize", synthesize),
            patch.object(gemini_speech, "split_speech", return_value=[b"Oui", b"Non"]),
            patch.object(gemini_speech, "remaining_today", return_value=50),
            # The batch's first piece holds the style line; read alone, each text is short.
            patch.object(gemini_speech, "wav_seconds", side_effect=[9.0, 1.0, 1.0, 1.0]),
        ):
            pieces = read_aloud.synthesize_group(["Oui", "Non"], "key", chain)
        self.assertEqual(calls[1:], ["Oui", "Non"])
        self.assertEqual([b"Oui", b"Non"], [piece for piece, _model in pieces])

    def test_a_run_stopped_by_a_spent_limit_keeps_its_clips_and_resumes(self) -> None:
        texts = {"one": "Un … deux.", "two": "Deux … trois.", "three": "Trois … quatre."}
        calls: list[list[str]] = []
        resumed = False

        def group_audio(
            group: list[str],
            key: object,
            chain: tuple[str, ...],
            *,
            language: SpeechLanguage,
            service_tier: str = "standard",
            budget: object = None,
        ) -> list[tuple[bytes, str]]:
            del key, chain, language, service_tier, budget
            calls.append(group)
            if len(calls) == 2 and not resumed:
                raise LimitError("spent")
            return [(b"wav", "gemini-3.8-flash-tts") for _ in group]

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "review"
            with (
                patch.object(gemini_speech, "synthesize_group", group_audio),
                patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
                patch.object(read_aloud, "encode_mp3", return_value=b"mp3"),
                patch.object(read_aloud, "audio_digest", return_value="hash"),
                patch.object(read_aloud, "live_keys", return_value=[("paid", "key")]),
                patch.object(read_aloud, "remaining_today", return_value=10),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                with self.assertRaises(LimitError):
                    read_aloud.generate(texts, output, max_budget_usd=1.0)
                saved = json.loads((output / "review.json").read_text())
                self.assertEqual(["one"], list(saved))
                self.assertEqual("gemini-3.8-flash-tts", saved["one"]["settings"]["model"])
                calls.clear()
                resumed = True
                read_aloud.generate(texts, output, max_budget_usd=1.0)  # resumes in the same folder
            self.assertEqual([["Deux … trois."], ["Trois … quatre."]], calls)
            self.assertEqual(
                {"one", "two", "three"}, set(json.loads((output / "review.json").read_text()))
            )

    def test_a_run_that_needs_more_requests_than_are_left_does_not_start(self) -> None:
        texts = {"a": "Un … deux.", "b": "Deux … trois."}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(read_aloud, "live_keys", return_value=[("paid", "key")]),
            patch.object(read_aloud, "remaining_today", return_value=1),
            patch.object(read_aloud, "mp3_encoder"),
            patch.object(gemini_speech, "synthesize_group") as synthesize_group,
            self.assertRaisesRegex(LimitError, "needs at least 2 requests"),
        ):
            read_aloud.generate(
                texts, Path(directory) / "review", "gemini-3.8-flash-tts", max_budget_usd=1.0
            )
        synthesize_group.assert_not_called()

    def test_a_request_goes_to_the_first_model_with_requests_left(self) -> None:
        chain = ("first", "second")
        with patch.object(
            gemini_speech,
            "remaining_today",
            side_effect=lambda m, tier="paid": 0 if m == "first" else 5,
        ):
            self.assertEqual("second", read_aloud.pick_model(chain))
        with (
            patch.object(gemini_speech, "remaining_today", return_value=0),
            self.assertRaisesRegex(LimitError, "No speech request is left"),
        ):
            read_aloud.pick_model(chain)

    def test_short_texts_share_one_call(self) -> None:
        self.assertEqual([["Jouer", "Rejouer"]], read_aloud.batches(["Jouer", "Rejouer"]))
        long = "x" * read_aloud.BATCH_CHARACTERS
        self.assertEqual([["Jouer"], [long]], read_aloud.batches(["Jouer", long]))


def pcm_row(key: str, samples: bytes = b"\x10\x00" * 2400) -> dict[str, Any]:
    import base64

    data = base64.b64encode(samples).decode()
    part = {"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": data}}
    return {"key": key, "response": {"candidates": [{"content": {"parts": [part]}}]}}


class GeminiBatchTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.review = Path(directory.name) / "review"
        patcher = patch.object(read_aloud, "api_key", return_value="key")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_batch_row_carries_only_the_text_and_language(self) -> None:
        # A style line before the text is read aloud by the TTS model; languageCode is a config field.
        request = read_aloud.speech_request("Bravo !")
        self.assertEqual(request["contents"], [{"parts": [{"text": "Bravo !"}]}])
        self.assertEqual(request["generationConfig"]["speechConfig"]["languageCode"], "fr-FR")
        self.assertNotIn("systemInstruction", request)

    def test_a_text_holding_a_voice_instruction_is_never_sent(self) -> None:
        styled = "Parle doucement, à un enfant de six ans. Lis seulement le texte : Oui !"
        for text in (styled, "Lis seulement ce texte : Oui !"):
            with (
                patch.object(gemini_batch, "upload") as upload,
                self.assertRaisesRegex(ReleaseError, "instruction to the voice"),
            ):
                read_aloud.batch_submit(
                    {"yes": text}, self.review, read_aloud.DEFAULT_MODEL, max_budget_usd=1.0
                )
            upload.assert_not_called()

    def test_batch_submit_requires_max_budget_before_uploading(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_MAX_BUDGET_USD", None)
            with (
                patch.object(gemini_batch, "upload") as upload,
                self.assertRaises(BudgetRequiredError),
            ):
                read_aloud.batch_submit({"one": "Bravo !"}, self.review, read_aloud.DEFAULT_MODEL)
            upload.assert_not_called()

    def test_a_batch_clip_too_long_for_its_text_is_not_kept(self) -> None:
        texts = {"one": "Bravo !", "three": "Encore"}
        with (
            patch.object(gemini_batch, "upload", return_value="files/x"),
            patch.object(gemini_batch, "submit", return_value="batches/x"),
        ):
            read_aloud.batch_submit(
                texts, self.review, read_aloud.DEFAULT_MODEL, max_budget_usd=1.0
            )
        display = read_json(self.review / "batch.json")["display"]
        done = {"done": True, "metadata": {"displayName": display}}
        with (
            patch.object(gemini_batch, "status", return_value=done),
            patch.object(gemini_batch, "results", return_value=[pcm_row("one"), pcm_row("three")]),
            patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
            # 400 frames of 24 ms: 9.6 s for « Bravo ! », as with a spoken style line.
            patch.object(read_aloud, "encode_mp3", side_effect=[MP3_FRAME * 400, MP3_FRAME * 2]),
            self.assertRaisesRegex(ReleaseError, "No usable Batch audio for: one"),
        ):
            read_aloud.batch_collect(self.review)
        self.assertEqual(set(read_json(self.review / "review.json")), {"three"})
        self.assertFalse((self.review / "one.mp3").exists())

    def test_duplicate_texts_are_sent_once_and_collected_for_every_key(self) -> None:
        texts = {"one": "Bravo !", "two": "Bravo !", "three": "Encore"}
        with (
            patch.object(gemini_batch, "upload", return_value="files/x") as upload,
            patch.object(gemini_batch, "submit", return_value="batches/x"),
        ):
            read_aloud.batch_submit(
                texts, self.review, read_aloud.DEFAULT_MODEL, max_budget_usd=1.0
            )
        rows = list(upload.call_args.args[2])
        self.assertEqual([row["key"] for row in rows], ["one", "three"])
        with self.assertRaises(ReleaseError):
            read_aloud.batch_submit(
                texts, self.review, read_aloud.DEFAULT_MODEL, max_budget_usd=1.0
            )

        display = read_json(self.review / "batch.json")["display"]
        done = {
            "done": True,
            "metadata": {"displayName": display, "state": "BATCH_STATE_SUCCEEDED"},
        }
        with (
            patch.object(gemini_batch, "status", return_value=done),
            patch.object(gemini_batch, "results", return_value=[pcm_row("one"), pcm_row("three")]),
            patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
            patch.object(read_aloud, "encode_mp3", return_value=MP3_FRAME * 2),
        ):
            read_aloud.batch_collect(self.review)
        review = read_json(self.review / "review.json")
        self.assertEqual(set(review), set(texts))
        self.assertEqual(
            review["two"]["settings"],
            {**read_aloud.BATCH_SETTINGS, "model": read_aloud.DEFAULT_MODEL},
        )
        self.assertIn(review["two"]["settings"], read_aloud.VOICE_SETTINGS)


class TranscribeTest(unittest.TestCase):
    def test_a_clip_too_long_for_its_text_is_flagged_despite_a_clean_transcript(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        (review / "short.mp3").write_bytes(MP3_FRAME * 40)
        (review / "styled.mp3").write_bytes(MP3_FRAME * 400)
        expected = {"short": {"text": "Oui !"}, "styled": {"text": "Oui !"}}
        (review / "review.json").write_text(json.dumps(expected))
        (review / "transcripts.json").write_text(
            json.dumps(
                {
                    "short": heard_record(MP3_FRAME * 40, "Oui"),
                    "styled": heard_record(MP3_FRAME * 400, "Oui"),
                }
            )
        )
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_MAX_BUDGET_USD", None)
            self.assertEqual(read_aloud.transcribe(review), ["styled"])

    def test_clips_are_sent_in_groups_and_a_stopped_run_resumes(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        expected = {f"c{n}": {"text": f"mot {n}"} for n in range(10)}
        for key in expected:
            (review / f"{key}.mp3").write_bytes(MP3_FRAME)
        (review / "review.json").write_text(json.dumps(expected))
        (review / "transcripts.json").write_text(
            json.dumps(
                {"c0": heard_record(MP3_FRAME, "mot 0"), "c1": heard_record(MP3_FRAME, "mot 1")}
            )
        )
        groups = []

        def heard(
            clips: list[Path],
            language: SpeechLanguage | None,
            _model: str,
            _api: str,
            *,
            tier: str = "paid",
            service_tier: str = "standard",
            budget: object = None,
            extra_standard_usd: float = 0.0,
        ) -> list[Heard]:
            del language, tier, service_tier, budget, extra_standard_usd
            keys = [clip.stem for clip in clips]
            groups.append(keys)
            return [Heard(text="faux" if key == "c9" else expected[key]["text"]) for key in keys]

        with (
            patch.object(gemini_speech, "transcribe_group", side_effect=heard),
            patch.object(read_aloud, "live_keys", return_value=[("paid", "key")]),
            patch.object(gemini_speech, "remaining_today", return_value=50),
        ):
            flagged = read_aloud.transcribe(review, max_budget_usd=1.0)
        self.assertEqual([len(group) for group in groups], [8])
        self.assertEqual(flagged, ["c9"])
        self.assertEqual(len(read_json(review / "transcripts.json")), 10)

    def _stub_transcribe(self, review: Path, texts: dict[str, str]) -> list[list[str]]:
        calls: list[list[str]] = []

        def heard(clips: list[Path], *_args: object, **_kwargs: object) -> list[Heard]:
            keys = [clip.stem for clip in clips]
            calls.append(keys)
            return [Heard(text=texts[key]) for key in keys]

        with (
            patch.object(gemini_speech, "transcribe_group", side_effect=heard),
            patch.object(read_aloud, "live_keys", return_value=[("paid", "key")]),
            patch.object(gemini_speech, "remaining_today", return_value=50),
        ):
            read_aloud.transcribe(review, max_budget_usd=1.0)
        return calls

    def test_a_regenerated_clip_is_transcribed_again(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        (review / "one.mp3").write_bytes(MP3_FRAME)
        (review / "two.mp3").write_bytes(MP3_FRAME)
        (review / "review.json").write_text(
            json.dumps({"one": {"text": "a"}, "two": {"text": "b"}})
        )
        texts = {"one": "a", "two": "b"}
        self.assertEqual([["one", "two"]], self._stub_transcribe(review, texts))
        self.assertEqual([], self._stub_transcribe(review, texts))
        (review / "two.mp3").write_bytes(MP3_FRAME * 2)
        self.assertEqual([["two"]], self._stub_transcribe(review, texts))
        saved = read_json(review / "transcripts.json")
        self.assertEqual(heard_record(MP3_FRAME * 2, "b"), saved["two"])
        self.assertEqual(heard_record(MP3_FRAME, "a"), saved["one"])

    def test_old_format_transcripts_without_a_hash_are_transcribed_again(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        (review / "one.mp3").write_bytes(MP3_FRAME)
        (review / "review.json").write_text(json.dumps({"one": {"text": "a"}}))
        (review / "transcripts.json").write_text(json.dumps({"one": "a"}))
        self.assertEqual([["one"]], self._stub_transcribe(review, {"one": "a"}))
        self.assertEqual(
            heard_record(MP3_FRAME, "a"), read_json(review / "transcripts.json")["one"]
        )

    def test_default_transcribe_model_is_flash_lite(self) -> None:
        self.assertEqual("gemini-3.5-flash-lite", read_aloud.TRANSCRIBE_MODEL)

    def test_transcribe_walks_full_ladder_on_daily_429(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        expected = {f"c{n}": {"text": f"mot {n}"} for n in range(10)}
        for key in expected:
            (review / f"{key}.mp3").write_bytes(MP3_FRAME)
        (review / "review.json").write_text(json.dumps(expected))
        calls: list[tuple[str, str, str, str, int]] = []
        spent: set[tuple[str, str]] = set()

        def fake_group(
            clips: list[Path],
            language: SpeechLanguage | None,
            model: str,
            api: str,
            *,
            tier: str = "paid",
            service_tier: str = "standard",
            budget: object = None,
            extra_standard_usd: float = 0.0,
        ) -> list[Heard]:
            del language, budget, extra_standard_usd
            keys = [clip.stem for clip in clips]
            calls.append((tier, api, model, service_tier, len(keys)))
            if tier == "free" and model == "gemini-3.5-flash-lite" and len(calls) == 2:
                raise read_aloud.DailyLimitSpent("free 3.5-flash-lite daily limit spent")
            if tier == "free" and model == "gemini-3.8-flash":
                raise read_aloud.DailyLimitSpent("free 3.8-flash daily limit spent")
            return [Heard(text=expected[k]["text"]) for k in keys]

        with (
            patch.object(
                read_aloud,
                "live_keys",
                return_value=[("free", "free-key"), ("paid", "paid-key")],
            ),
            patch.object(
                gemini_speech,
                "remaining_today",
                side_effect=lambda m, tier="paid": 0 if (tier, m) in spent else 50,
            ),
            patch.object(
                gemini_speech,
                "mark_spent",
                side_effect=lambda m, tier="paid": spent.add((tier, m)),
            ),
            patch.object(gemini_speech, "transcribe_group", side_effect=fake_group),
        ):
            flagged = read_aloud.transcribe(review, max_budget_usd=1.0)
        self.assertEqual([], flagged)
        self.assertEqual(
            [
                ("free", "free-key", "gemini-3.5-flash-lite", "standard", 8),
                ("free", "free-key", "gemini-3.5-flash-lite", "standard", 2),
                ("free", "free-key", "gemini-3.8-flash", "standard", 2),
                ("paid", "paid-key", "gemini-3.5-flash-lite", "flex", 2),
            ],
            calls,
        )

    def test_transcribe_batch_submits_and_collects_groups(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        expected = {"one": {"text": "Oui !"}, "two": {"text": "Non !"}}
        for key in expected:
            (review / f"{key}.mp3").write_bytes(MP3_FRAME * 2)
        (review / "review.json").write_text(json.dumps(expected))
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_MAX_BUDGET_USD", None)
            with self.assertRaises(BudgetRequiredError):
                read_aloud.transcribe_batch_submit(review)
        with (
            patch.object(read_aloud, "api_key", return_value="paid-key"),
            patch.object(gemini_batch, "upload", return_value="files/t") as upload,
            patch.object(gemini_batch, "submit", return_value="batches/t") as submit,
        ):
            read_aloud.transcribe_batch_submit(review, max_budget_usd=1.0)
        rows = list(upload.call_args.args[2])
        self.assertEqual(1, len(rows))
        self.assertEqual("group-0", rows[0]["key"])
        self.assertEqual(read_aloud.TRANSCRIBE_MODEL, submit.call_args.args[1])

        display = read_json(review / "transcribe-batch.json")["display"]
        done = {"done": True, "metadata": {"displayName": display}}
        batch_row = {
            "key": "group-0",
            "response": {
                "candidates": [{"content": {"parts": [{"text": json.dumps(["Oui !", "Faux !"])}]}}]
            },
        }
        with (
            patch.object(read_aloud, "api_key", return_value="paid-key"),
            patch.object(gemini_batch, "status", return_value=done),
            patch.object(gemini_batch, "results", return_value=[batch_row]),
        ):
            flagged = read_aloud.transcribe_batch_collect(review)
        self.assertEqual(["two"], flagged)
        self.assertEqual(
            {
                "one": heard_record(MP3_FRAME * 2, "Oui !"),
                "two": heard_record(MP3_FRAME * 2, "Faux !"),
            },
            read_json(review / "transcripts.json"),
        )


class FreeToPaidTtsFailoverTest(unittest.TestCase):
    def test_tts_uses_free_tier_before_paid_flex(self) -> None:
        calls: list[tuple[str, str, str, str]] = []

        def fake_synth(
            text: str,
            key: str,
            model: str = read_aloud.DEFAULT_MODEL,
            *,
            language: SpeechLanguage,
            tier: str = "paid",
            service_tier: str = "standard",
        ) -> bytes:
            del text, language
            calls.append((tier, key, model, service_tier))
            if tier == "free" and model == read_aloud.DEFAULT_MODEL:
                raise read_aloud.DailyLimitSpent("free lite spent")
            return b"wav"

        free_remaining = {
            ("free", read_aloud.DEFAULT_MODEL): 1,
            ("free", read_aloud.FLASH_MODEL): 0,
            ("paid", read_aloud.DEFAULT_MODEL): 10,
            ("paid", read_aloud.FLASH_MODEL): 10,
        }

        def remaining(model: str, tier: str = "paid") -> int:
            return free_remaining[(tier, model)]

        def spend(model: str, tier: str = "paid") -> None:
            free_remaining[(tier, model)] = 0

        with (
            patch.object(gemini_speech, "synthesize", side_effect=fake_synth),
            patch.object(gemini_speech, "remaining_today", side_effect=remaining),
            patch.object(gemini_speech, "mark_spent", side_effect=spend),
            patch.object(gemini_speech, "wav_seconds", return_value=1.0),
        ):
            pieces = read_aloud.synthesize_group(
                ["Bonjour."],
                [("free", "free-k"), ("paid", "paid-k")],
                read_aloud.TTS_CHAIN,
                service_tier="flex",
            )
        self.assertEqual([(b"wav", read_aloud.DEFAULT_MODEL)], pieces)
        self.assertEqual(
            [
                ("free", "free-k", read_aloud.DEFAULT_MODEL, "standard"),
                ("paid", "paid-k", read_aloud.DEFAULT_MODEL, "flex"),
            ],
            calls,
        )

    def test_flex_service_tier_is_added_only_when_requested(self) -> None:
        self.assertEqual(
            "flex",
            read_aloud._interaction_body("Bonjour", read_aloud.DEFAULT_MODEL, "flex")[
                "service_tier"
            ],
        )
        self.assertNotIn(
            "service_tier",
            read_aloud._interaction_body("Bonjour", read_aloud.DEFAULT_MODEL, "standard"),
        )
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory)
            (review / "a.mp3").write_bytes(MP3_FRAME)
            self.assertEqual(
                "flex",
                read_aloud.transcribe_request(review, ["a"], service_tier="flex")["serviceTier"],
            )
            self.assertNotIn(
                "serviceTier",
                read_aloud.transcribe_request(review, ["a"], service_tier="standard"),
            )

    def test_flex_503_retries_with_backoff_then_falls_back_to_standard(self) -> None:
        with patch("gemini_speech.time.sleep") as sleep:
            self.assertEqual("flex", read_aloud._handle_flex_503(0, "flex", "test"))
            self.assertEqual("standard", read_aloud._handle_flex_503(3, "flex", "test"))
            self.assertIsNone(read_aloud._handle_flex_503(4, "flex", "test"))
            self.assertIsNone(read_aloud._handle_flex_503(0, "standard", "test"))
        sleep.assert_called_once_with(5)

    def test_plan_prints_both_free_and_paid_remaining_budgets(self) -> None:
        buf = io.StringIO()
        with (
            patch.object(read_aloud, "optional_api_key", return_value="free-key"),
            patch.object(
                read_aloud,
                "remaining_today",
                side_effect=lambda _m, tier="paid": 12 if tier == "free" else 88,
            ),
            patch("sys.stdout", buf),
        ):
            read_aloud.plan({"a": "Bonjour."}, "auto", read_aloud.BATCH_CHARACTERS)
        output = buf.getvalue()
        self.assertIn("(free): 12 requests left today", output)
        self.assertIn("(paid): 88 requests left today", output)
        self.assertIn("Estimated Paid cost", output)

    def test_free_only_generate_runs_at_zero_budget_and_blocks_paid_failover(self) -> None:
        texts = {"one": "Un … deux.", "two": "Deux … trois."}
        calls: list[str] = []

        def fake_synth(
            _text: str,
            _key: str,
            _model: str = read_aloud.DEFAULT_MODEL,
            *,
            language: SpeechLanguage,
            tier: str = "paid",
            service_tier: str = "standard",
        ) -> bytes:
            del language, service_tier
            calls.append(tier)
            return b"wav"

        free_left = {"free": 1, "paid": 10}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "review"
            with (
                patch.object(
                    read_aloud,
                    "live_keys",
                    return_value=[("free", "free-k"), ("paid", "paid-k")],
                ),
                patch.object(
                    read_aloud,
                    "remaining_today",
                    side_effect=lambda _m, tier="paid": free_left[tier],
                ),
                patch.object(
                    gemini_speech,
                    "remaining_today",
                    side_effect=lambda _m, tier="paid": free_left[tier],
                ),
                patch.object(gemini_speech, "synthesize", side_effect=fake_synth),
                patch.object(gemini_speech, "wav_seconds", return_value=1.0),
                patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
                patch.object(read_aloud, "encode_mp3", return_value=b"mp3"),
                patch.object(read_aloud, "audio_digest", return_value="hash"),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                # Consume first clip on Free tier, then simulate Free exhausted for second clip.
                def step_and_exhaust(
                    text: str,
                    key: str,
                    model: str = read_aloud.DEFAULT_MODEL,
                    *,
                    language: SpeechLanguage,
                    tier: str = "paid",
                    service_tier: str = "standard",
                ) -> bytes:
                    free_left["free"] = 0
                    return fake_synth(
                        text, key, model, language=language, tier=tier, service_tier=service_tier
                    )

                with (
                    patch.object(gemini_speech, "synthesize", side_effect=step_and_exhaust),
                    self.assertRaises(BudgetExceededError),
                ):
                    read_aloud.generate(texts, output, max_budget_usd=0.0)
            self.assertEqual(["free"], calls)
            self.assertEqual(["one"], list(read_json(output / "review.json")))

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
            result, used_model = read_aloud._synthesize_with_failover(
                "Bonjour !",
                [("paid", "paid-k")],
                (read_aloud.DEFAULT_MODEL,),
                service_tier="flex",
                budget=budget,
            )
        self.assertEqual(b"wav-bytes", result)
        self.assertEqual(read_aloud.DEFAULT_MODEL, used_model)
        self.assertEqual("flex", seen_bodies[0].get("service_tier"))
        self.assertNotIn("service_tier", seen_bodies[1])
        # Preserve speech_metadata style annotation when falling back from Flex to Standard.
        content0 = seen_bodies[1]["input"][0]["content"][0]
        self.assertEqual(read_aloud.LANGUAGE.style, content0["annotations"][0]["style"])
        std_cost = estimate_tts_usd(
            ["Bonjour !"], read_aloud.DEFAULT_MODEL, tier="paid", mode="standard"
        )
        self.assertEqual(1, budget.paid_requests)
        self.assertAlmostEqual(std_cost, budget.spent_usd)

    def test_flex_503_budget_exceeded_and_daily_429_refunds_upgrade(self) -> None:
        flex_cost = estimate_tts_usd(
            ["Bonjour !"], read_aloud.DEFAULT_MODEL, tier="paid", mode="flex"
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
            read_aloud._synthesize_with_failover(
                "Bonjour !",
                [("paid", "paid-k")],
                (read_aloud.DEFAULT_MODEL,),
                service_tier="flex",
                budget=tight_budget,
            )

        # Next: 503 upgrades Flex -> Standard, then Standard hits daily 429; both est and upgrade refund.
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory)
            (review / "a.mp3").write_bytes(MP3_FRAME * 10)
            budget = BudgetTracker(1.0)
            stt_flex = estimate_stt_usd(
                1.0, 1, read_aloud.TRANSCRIBE_MODEL, tier="paid", mode="flex"
            )
            stt_std = estimate_stt_usd(
                1.0, 1, read_aloud.TRANSCRIBE_MODEL, tier="paid", mode="standard"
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
                self.assertRaises(read_aloud.DailyLimitSpent),
            ):
                read_aloud.transcribe_group(
                    review,
                    ["a"],
                    read_aloud.TRANSCRIBE_MODEL,
                    "paid-k",
                    tier="paid",
                    service_tier="flex",
                    budget=budget,
                    extra_standard_usd=extra,
                )
            self.assertEqual(["flex", None], seen_service_tiers)
            self.assertAlmostEqual(stt_flex, budget.spent_usd)
            self.assertEqual(1, budget.paid_requests)


class FakeSpeechEngine:
    """In-memory SpeechEngine recording every SpeechLanguage and returning scripted transcripts."""

    name: str = "fake"
    default_tts_model: str = "fake-tts"
    tts_models: tuple[str, ...] = ("fake-tts",)
    default_stt_model: str = "fake-stt"
    default_language_check_model: str = "fake-lang-stt"

    def __init__(self, responses: dict[str, Heard] | None = None) -> None:
        self.responses = responses or {}
        self.synth_calls: list[tuple[list[str], str]] = []
        self.transcribe_calls: list[tuple[list[str], str | None]] = []

    def live_settings(self, language: SpeechLanguage, model: str | None = None) -> dict[str, str]:
        return {
            "engine": self.name,
            "model": model or self.default_tts_model,
            "voice": "Fake",
            "language": language.speech_code,
            "style": language.style,
            "audioformat": "mp3",
            "audiobitrate": "48",
        }

    def batch_settings(self, language: SpeechLanguage, model: str | None = None) -> dict[str, str]:
        return {**self.live_settings(language, model), "style": ""}

    def accepted_settings(self, language: SpeechLanguage) -> list[dict[str, str]]:
        return [self.live_settings(language), self.batch_settings(language)]

    def synthesize_group(
        self,
        group: list[str],
        language: SpeechLanguage,
        model: str = "auto",
        **options: Any,
    ) -> list[tuple[bytes, str]]:
        del model, options
        self.synth_calls.append((list(group), language.speech_code))
        return [(b"wav", self.default_tts_model) for _ in group]

    def transcribe_group(
        self,
        clips: list[Path],
        language: SpeechLanguage | None,
        model: str = "auto",
        **options: Any,
    ) -> list[Heard]:
        del model, options
        keys = [clip.stem for clip in clips]
        self.transcribe_calls.append((keys, None if language is None else language.speech_code))
        return [self.responses.get(key, Heard(text=key, language="fr")) for key in keys]


class SpeechEngineAndLanguageCheckTest(unittest.TestCase):
    def test_fake_engine_receives_each_apps_speech_code_end_to_end(self) -> None:
        for app_id, expected_code in (
            ("petits-pas", "fr-FR"),
            ("kleine-stapjes", "nl-NL"),
            ("little-steps", "en-IN"),
        ):
            lang = languages.speech_for_app(app_id)
            engine = FakeSpeechEngine(
                {"hello": Heard(text="Bonjour.", language=lang.primary_language)}
            )
            with tempfile.TemporaryDirectory() as directory:
                review = Path(directory) / "review"
                with (
                    patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
                    patch.object(read_aloud, "encode_mp3", return_value=MP3_FRAME * 2),
                    patch("sys.stdout", new_callable=io.StringIO),
                ):
                    read_aloud.generate(
                        {"hello": "Bonjour."},
                        review,
                        language=lang,
                        engine=engine,
                    )
                review_json = read_json(review / "review.json")
                self.assertEqual(review_json["hello"]["settings"]["engine"], "fake")
                self.assertEqual(review_json["hello"]["settings"]["language"], expected_code)
                self.assertEqual([(["Bonjour."], expected_code)], engine.synth_calls)

                with patch("sys.stdout", new_callable=io.StringIO):
                    self.assertEqual(
                        [],
                        read_aloud.transcribe(review, language=lang, engine=engine),
                    )
                    self.assertEqual(
                        [],
                        read_aloud.language_check(review, language=lang, engine=engine),
                    )
                self.assertEqual(
                    [(["hello"], expected_code), (["hello"], None)],
                    engine.transcribe_calls,
                )

    def test_language_check_flags_wrong_language_and_lookalikes_and_resumes(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        engine = FakeSpeechEngine(
            {
                "good": Heard(text="elles", language="fr"),
                "bad-lang": Heard(text="Else", language="en"),
                "lookalike": Heard(text="els", language="fr"),
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "audio"
            state = Path(directory) / "state"
            audio.mkdir()
            for key in ("good", "bad-lang", "lookalike"):
                (audio / f"{key}.mp3").write_bytes(MP3_FRAME * 2)
            manifest = {
                "required": {},
                "clips": {
                    key: {
                        "text": "Elles",
                        "settings": read_aloud.SETTINGS,
                        "approval": {
                            "text": "Elles",
                            "settings": read_aloud.SETTINGS,
                            "by": "Parent",
                            "date": "2026-12-13",
                            "sha256": hashlib.sha256(MP3_FRAME * 2).hexdigest(),
                        },
                    }
                    for key in ("good", "bad-lang", "lookalike")
                },
            }
            manifest_path = audio / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            # Seed one already-checked entry to confirm resume skips it.
            state.mkdir()
            (state / "language-check.json").write_text(
                json.dumps(
                    {
                        "good": {
                            "transcript": "elles",
                            "language": "fr",
                            "engine": "fake",
                            "model": "fake-lang-stt",
                            "date": "2026-12-14",
                        }
                    }
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                flagged = read_aloud.language_check(
                    audio,
                    language=fr,
                    engine=engine,
                    state_dir=state,
                    record_manifest=manifest_path,
                )
            self.assertEqual(["bad-lang", "lookalike"], flagged)
            self.assertEqual([(["bad-lang"], None), (["lookalike"], None)], engine.transcribe_calls)
            self.assertIn("heard as en: 'Else'", buf.getvalue())
            self.assertIn("look-alike 'els' for 'elles'", buf.getvalue())

            updated = read_json(manifest_path)["clips"]
            self.assertIn("languageCheck", updated["good"]["approval"])
            self.assertNotIn("languageCheck", updated["bad-lang"]["approval"])
            self.assertNotIn("languageCheck", updated["lookalike"]["approval"])

    def test_language_check_batch_submit_and_collect(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory) / "review"
            state_dir = Path(directory) / "state"
            review.mkdir()
            for key in ("good", "bad"):
                (review / f"{key}.mp3").write_bytes(MP3_FRAME * 2)
            (review / "review.json").write_text(
                json.dumps({"good": {"text": "Elles"}, "bad": {"text": "Elles"}}),
                encoding="utf-8",
            )
            with (
                patch.object(read_aloud, "api_key", return_value="paid-key"),
                patch.object(gemini_batch, "upload", return_value="files/lc") as upload,
                patch.object(gemini_batch, "submit", return_value="batches/lc"),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                read_aloud.language_check_batch_submit(
                    review, max_budget_usd=1.0, state_dir=state_dir, language=fr
                )
            rows = list(upload.call_args.args[2])
            self.assertEqual(["good", "bad"], [row["key"] for row in rows])
            self.assertEqual(
                ["transcript", "language"],
                rows[0]["request"]["generationConfig"]["responseSchema"]["required"],
            )

            display = read_json(state_dir / "language-check-batch.json")["display"]
            done = {"done": True, "metadata": {"displayName": display}}
            batch_rows = [
                {
                    "key": "good",
                    "response": {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [{"text": '{"transcript":"elles","language":"fr"}'}]
                                }
                            }
                        ]
                    },
                },
                {
                    "key": "bad",
                    "response": {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [{"text": '{"transcript":"Else","language":"en"}'}]
                                }
                            }
                        ]
                    },
                },
            ]
            with (
                patch.object(read_aloud, "api_key", return_value="paid-key"),
                patch.object(gemini_batch, "status", return_value=done),
                patch.object(gemini_batch, "results", return_value=batch_rows),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                flagged = read_aloud.language_check_batch_collect(
                    review, state_dir=state_dir, language=fr
                )
            self.assertEqual(["bad"], flagged)

    def test_gemini_request_builders_include_language_and_thinking_config(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        nl = languages.speech_for_app("kleine-stapjes")
        live_body = gemini_speech.interaction_body(
            "Elles", read_aloud.DEFAULT_MODEL, "standard", fr
        )
        self.assertEqual(
            [{"voice": "Kore", "language": "fr-FR"}],
            live_body["generation_config"]["speech_config"],
        )
        batch_body = gemini_speech.speech_request("want", nl)
        self.assertEqual("nl-NL", batch_body["generationConfig"]["speechConfig"]["languageCode"])

        with tempfile.TemporaryDirectory() as directory:
            clip = Path(directory) / "a.mp3"
            clip.write_bytes(MP3_FRAME)
            req_lite = gemini_speech.transcribe_request([clip], fr, model="gemini-3.5-flash-lite")
            self.assertEqual(
                {"thinkingLevel": "minimal"}, req_lite["generationConfig"]["thinkingConfig"]
            )
            req_flash = gemini_speech.transcribe_request([clip], fr, model="gemini-3.8-flash")
            self.assertEqual({"thinkingBudget": 0}, req_flash["generationConfig"]["thinkingConfig"])
            req_v1 = gemini_speech.transcribe_request([clip], fr, model="gemini-transcribe-1")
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

    def test_risky_alone_words_are_never_batched_and_homophones_are_logged(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        self.assertEqual(
            [["Elles"], ["Jouer", "Rejouer"]],
            read_aloud.batches(["Elles", "Jouer", "Rejouer"], language=fr),
        )
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory)
            (review / "v.mp3").write_bytes(MP3_FRAME * 2)
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                flagged = read_aloud._flag_transcripts(
                    review,
                    {"v": {"text": "Tu chantes"}},
                    {"v": "tu chante"},
                    language=fr,
                )
            self.assertEqual([], flagged)
            self.assertIn("homophone 'chantes'/'chante'", buf.getvalue())

    def test_check_enforces_language_check_and_settings_language(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory)
            clip = audio / "welcome.mp3"
            clip.write_bytes(MP3_FRAME * 2)
            sha = hashlib.sha256(clip.read_bytes()).hexdigest()
            legacy_settings = {
                "model": read_aloud.DEFAULT_MODEL,
                "voice": "Kore",
                "style": fr.style,
                "audioformat": "mp3",
                "audiobitrate": "48",
            }
            approval: dict[str, Any] = {
                "text": "Bienvenue.",
                "settings": legacy_settings,
                "by": "Parent",
                "date": "2026-12-13",
                "sha256": sha,
            }
            manifest: dict[str, Any] = {
                "required": {"welcome": "Bienvenue."},
                "clips": {
                    "welcome": {
                        "text": "Bienvenue.",
                        "settings": legacy_settings,
                        "approval": approval,
                    }
                },
            }
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            with self.assertRaisesRegex(ReleaseError, "missing.*languageCheck"):
                read_aloud.check(audio, fr, require_language_check=True)

            lang_check_record = {
                "engine": "gemini",
                "model": "gemini-3.5-flash-lite",
                "heard": "en",
                "date": "2026-12-14",
            }
            approval["languageCheck"] = lang_check_record
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ReleaseError, "languageCheck heard 'en', expected 'fr'"):
                read_aloud.check(audio, fr, require_language_check=True)

            lang_check_record["heard"] = "fr"
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            read_aloud.check(
                audio, fr, require_language_check=True
            )  # legacy settings + valid check

            wrong_lang_settings = {**read_aloud.SETTINGS, "language": "en-IN"}
            manifest["clips"]["welcome"]["settings"] = wrong_lang_settings
            approval["settings"] = wrong_lang_settings
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ReleaseError, "unsupported voice settings"):
                read_aloud.check(audio, fr, require_language_check=True)

            missing_lang_with_engine = {
                key: value for key, value in read_aloud.SETTINGS.items() if key != "language"
            }
            manifest["clips"]["welcome"]["settings"] = missing_lang_with_engine
            approval["settings"] = missing_lang_with_engine
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ReleaseError, "unsupported voice settings"):
                read_aloud.check(audio, fr, require_language_check=True)

    def test_carrier_phrase_anchoring_keeps_second_piece_and_never_falls_back_alone(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        engine = FakeSpeechEngine()

        def fake_synth_group(
            group: list[str], language: SpeechLanguage, model: str = "auto", **options: Any
        ) -> list[tuple[bytes, str]]:
            del model, options
            engine.synth_calls.append((list(group), language.speech_code))
            return [(b"carrier-wav", "fake-tts"), (b"target-wav", "fake-tts")]

        encoded_inputs: list[bytes] = []

        def fake_encode(_enc: Any, wav: bytes) -> bytes:
            encoded_inputs.append(wav)
            return MP3_FRAME * 2

        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory) / "review"
            with (
                patch.object(engine, "synthesize_group", side_effect=fake_synth_group),
                patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
                patch.object(read_aloud, "encode_mp3", side_effect=fake_encode),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                read_aloud.generate(
                    {"word": "venons"}, review, language=fr, engine=engine, use_carrier=True
                )
        self.assertEqual([([fr.carrier_prefix, "venons"], "fr-FR")], engine.synth_calls)
        self.assertEqual([b"target-wav"], encoded_inputs)

        # Gemini allow_split=False must raise rather than split and call text alone.
        seen_inputs: list[str] = []

        def synth_raw(text: str, *_args: Any, **_kwargs: Any) -> bytes:
            seen_inputs.append(text)
            return b"raw-wav"

        with (
            patch.object(gemini_speech, "synthesize", side_effect=synth_raw),
            patch.object(
                gemini_speech,
                "split_speech",
                side_effect=ReleaseError("Could not find a pause"),
            ),
            patch("sys.stderr", new_callable=io.StringIO),
            self.assertRaisesRegex(ReleaseError, "Could not isolate carrier-anchored"),
        ):
            gemini_speech.synthesize_group(
                [fr.carrier_prefix, "venons"],
                "paid-key",
                (read_aloud.FLASH_MODEL,),
                language=fr,
                allow_split=False,
            )
        self.assertEqual(2, len(seen_inputs))
        self.assertTrue(all(fr.carrier_prefix in item for item in seen_inputs))

    def test_ambiguous_short_word_exception_is_strictly_guarded(self) -> None:
        nl = languages.speech_for_app("kleine-stapjes")
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory)
            clip = audio / "mars.mp3"
            clip.write_bytes(MP3_FRAME * 2)
            sha = hashlib.sha256(clip.read_bytes()).hexdigest()
            nl_settings = gemini_speech.GeminiEngine().live_settings(nl, read_aloud.FLASH_MODEL)
            approval: dict[str, Any] = {
                "text": "Mars",
                "settings": nl_settings,
                "by": "Reviewer",
                "date": "2026-12-14",
                "sha256": sha,
                "languageCheck": {
                    "engine": "gemini",
                    "model": "gemini-3.5-flash-lite",
                    "heard": "fr",
                    "status": "ambiguous-short-word",
                    "note": "Latin planet name; carrier + hinted transcribe-1 passed; parent listen",
                    "date": "2026-12-14",
                },
            }
            manifest: dict[str, Any] = {
                "required": {"mars": "Mars"},
                "clips": {"mars": {"text": "Mars", "settings": nl_settings, "approval": approval}},
            }
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            read_aloud.check(audio, nl, require_language_check=True)

            # Missing note must fail.
            approval["languageCheck"]["note"] = ""
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ReleaseError, "non-empty note"):
                read_aloud.check(audio, nl, require_language_check=True)

            # 3+ word sentence must fail.
            approval["languageCheck"]["note"] = "ok"
            manifest["required"]["mars"] = "Dit is een zin."
            manifest["clips"]["mars"]["text"] = "Dit is een zin."
            approval["text"] = "Dit is een zin."
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ReleaseError, "1-2 word clips"):
                read_aloud.check(audio, nl, require_language_check=True)

            # Legacy settings without language must fail.
            manifest["required"]["mars"] = "Mars"
            manifest["clips"]["mars"]["text"] = "Mars"
            approval["text"] = "Mars"
            legacy_settings = {
                "model": read_aloud.FLASH_MODEL,
                "voice": "Kore",
                "style": nl.style,
                "audioformat": "mp3",
                "audiobitrate": "48",
            }
            manifest["clips"]["mars"]["settings"] = legacy_settings
            approval["settings"] = legacy_settings
            (audio / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ReleaseError, "requires settings.language"):
                read_aloud.check(audio, nl, require_language_check=True)

    def test_transcribe_batch_supports_transcribe_v1_one_clip_per_row(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory)
            for clip_key in ("salut", "merci"):
                (review / f"{clip_key}.mp3").write_bytes(MP3_FRAME * 2)
            (review / "review.json").write_text(
                json.dumps({"salut": {"text": "Bonjour."}, "merci": {"text": "Merci."}}),
                encoding="utf-8",
            )
            uploaded: list[dict[str, Any]] = []

            def fake_upload(_key: str, _display: str, rows: Any) -> str:
                uploaded.extend(rows)
                return "files/src"

            responses = [
                {
                    "key": "group-0",
                    "response": {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "audioTranscription": {
                                                "text": "Bonjour.",
                                                "languageCode": "fr-FR",
                                            }
                                        }
                                    ]
                                }
                            }
                        ]
                    },
                },
                {
                    "key": "group-1",
                    "response": {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "audioTranscription": {
                                                "text": "Merci.",
                                                "languageCode": "fr-FR",
                                            }
                                        }
                                    ]
                                }
                            }
                        ]
                    },
                },
            ]
            with (
                patch.object(read_aloud, "api_key", return_value="paid-key"),
                patch.object(gemini_batch, "upload", side_effect=fake_upload),
                patch.object(gemini_batch, "submit", return_value="batches/tv1"),
                patch.object(
                    gemini_batch,
                    "status",
                    return_value={
                        "done": True,
                        "metadata": {
                            "state": "BATCH_STATE_SUCCEEDED",
                            "displayName": "",
                        },
                    },
                ) as status_mock,
                patch.object(gemini_batch, "results", return_value=responses),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                read_aloud.transcribe_batch_submit(
                    review,
                    gemini_speech.TRANSCRIBE_DEDICATED_MODEL,
                    max_budget_usd=0.05,
                    language=fr,
                )
                self.assertEqual(2, len(uploaded))
                self.assertEqual(
                    ["fr-FR"],
                    uploaded[0]["request"]["generationConfig"]["audioTranscriptionConfig"][
                        "languageCodes"
                    ],
                )
                state = read_json(review / "transcribe-batch.json")
                status_mock.return_value["metadata"]["displayName"] = state["display"]
                flagged = read_aloud.transcribe_batch_collect(review, language=fr)
            self.assertEqual([], flagged)
            saved = read_json(review / "transcripts.json")
            self.assertEqual(
                {"salut": "Bonjour.", "merci": "Merci."},
                {key: record["text"] for key, record in saved.items()},
            )
            self.assertTrue(all(len(record["sha256"]) == 64 for record in saved.values()))

    def test_batch_collect_commands_reject_mismatched_app_language_and_bad_keys(self) -> None:
        fr = languages.speech_for_app("petits-pas")
        nl = languages.speech_for_app("kleine-stapjes")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "batch.json").write_text(
                json.dumps(
                    {
                        "display": "d",
                        "model": read_aloud.DEFAULT_MODEL,
                        "language": fr.speech_code,
                        "texts": {"a": "Un"},
                        "aliases": {"a": "a"},
                        "job": "batches/1",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ReleaseError, "saved batch language 'fr-FR'.*'nl-NL'"):
                read_aloud.batch_collect(root, language=nl)

            (root / "review.json").write_text(json.dumps({"a": {"text": "Un"}}), encoding="utf-8")
            (root / "transcribe-batch.json").write_text(
                json.dumps(
                    {
                        "display": "d",
                        "model": read_aloud.TRANSCRIBE_MODEL,
                        "language": fr.speech_code,
                        "groups": {"group-0": ["a"]},
                        "job": "batches/2",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ReleaseError, "saved batch language 'fr-FR'.*'nl-NL'"):
                read_aloud.transcribe_batch_collect(root, language=nl)

            (root / "language-check-batch.json").write_text(
                json.dumps(
                    {
                        "display": "d",
                        "model": gemini_speech.LANGUAGE_CHECK_MODEL,
                        "language": fr.speech_code,
                        "keys": "not-a-list",
                        "job": "batches/3",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ReleaseError, "invalid language-check batch state types"):
                read_aloud.language_check_batch_collect(root, language=fr)

            (root / "language-check-batch.json").write_text(
                json.dumps(
                    {
                        "display": "d",
                        "model": gemini_speech.LANGUAGE_CHECK_MODEL,
                        "language": fr.speech_code,
                        "keys": ["a"],
                        "job": "batches/3",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ReleaseError, "saved batch language 'fr-FR'.*'nl-NL'"):
                read_aloud.language_check_batch_collect(root, language=nl)

            fake_engine = FakeSpeechEngine()
            with self.assertRaisesRegex(ReleaseError, "supports only the 'gemini'"):
                read_aloud.plan(
                    {"a": "Un"}, read_aloud.DEFAULT_MODEL, 600, language=fr, engine=fake_engine
                )
            with self.assertRaisesRegex(ReleaseError, "supports only the 'gemini'"):
                read_aloud.batch_submit(
                    {"a": "Un"},
                    root / "out",
                    read_aloud.DEFAULT_MODEL,
                    max_budget_usd=0.05,
                    language=fr,
                    engine=fake_engine,
                )
