import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import read_aloud  # noqa: E402
from language_packs.en import INDIAN_ENGLISH  # noqa: E402
from language_packs.fr import FRENCH  # noqa: E402
from language_packs.nl import DUTCH  # noqa: E402
from languages import speech_for_app as for_app  # noqa: E402
from release import ReleaseError  # noqa: E402

MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)


def heard_records(heard: dict[str, str]) -> dict[str, dict[str, str]]:
    """transcripts.json entries, each heard alone, for clips whose bytes are MP3_FRAME * 40."""
    digest = hashlib.sha256(MP3_FRAME * 40).hexdigest()
    return {key: {"text": text, "sha256": digest, "alone": "yes"} for key, text in heard.items()}


class SpeechLanguageTest(unittest.TestCase):
    def test_each_app_speaks_its_own_registered_language(self) -> None:
        self.assertIs(for_app("petits-pas"), FRENCH)
        self.assertIs(for_app("kleine-stapjes"), DUTCH)
        self.assertIs(for_app("little-steps"), INDIAN_ENGLISH)

    def test_each_speech_language_defines_bcp47_code_and_verification_lists(self) -> None:
        for app_id, expected_code, expected_primary in (
            ("petits-pas", "fr-FR", "fr"),
            ("kleine-stapjes", "nl-NL", "nl"),
            ("little-steps", "en-IN", "en"),
        ):
            with self.subTest(app_id=app_id):
                lang = for_app(app_id)
                self.assertRegex(lang.speech_code, r"^[a-z]{2,3}-[A-Z]{2}$")
                self.assertEqual(lang.speech_code, expected_code)
                self.assertEqual(lang.primary_language, expected_primary)
                self.assertTrue(lang.homophones)
                self.assertTrue(lang.lookalikes)
                self.assertTrue(lang.risky_alone)
                self.assertTrue(lang.carrier_prefix)
                self.assertFalse(lang.voice_instruction.search(lang.carrier_prefix))
                for word, traps in lang.lookalikes.items():
                    self.assertNotIn(word, traps, f"{word} must not map to itself in lookalikes")

    def test_lookalike_and_homophone_helpers_catch_cross_language_traps(self) -> None:
        self.assertIsNotNone(FRENCH.lookalike_finding("Elles", "Else"))
        self.assertIsNotNone(FRENCH.lookalike_finding("Elles", "els"))
        self.assertIsNotNone(FRENCH.lookalike_finding("Elles", "L's"))
        self.assertIsNotNone(FRENCH.lookalike_finding("est", "It's"))
        self.assertIsNotNone(FRENCH.lookalike_finding("est", "East"))
        self.assertIsNone(FRENCH.lookalike_finding("Elles", "Elles"))
        self.assertIsNone(FRENCH.lookalike_finding("on", "on"))
        self.assertEqual(("chantes", "chante"), FRENCH.homophone_match("Tu chantes", "tu chante"))

        self.assertIsNotNone(DUTCH.lookalike_finding("is", "ease"))
        self.assertIsNotNone(DUTCH.lookalike_finding("die", "dye"))
        self.assertIsNone(DUTCH.lookalike_finding("want", "want"))
        self.assertEqual(("wordt", "word"), DUTCH.homophone_match("Het wordt", "het word"))

        self.assertIsNotNone(INDIAN_ENGLISH.lookalike_finding("two", "tu"))
        self.assertIsNone(INDIAN_ENGLISH.lookalike_finding("read", "read"))
        self.assertEqual(
            ("their", "there"), INDIAN_ENGLISH.homophone_match("their book", "there book")
        )
        self.assertIn("read", INDIAN_ENGLISH.risky_alone)
        self.assertIn("elles", FRENCH.risky_alone)
        self.assertIn("want", DUTCH.risky_alone)

    def test_french_adapter_keeps_the_read_aloud_names(self) -> None:
        self.assertIs(read_aloud.LANGUAGE, FRENCH)
        self.assertEqual(read_aloud.SETTINGS["style"], FRENCH.style)
        self.assertEqual(read_aloud.VOICE_SETTINGS, read_aloud.voice_settings(FRENCH))
        self.assertEqual(FRENCH.comparable("trois quarts"), FRENCH.comparable("3/4"))

    def test_dutch_transcripts_match_spellings_that_sound_alike(self) -> None:
        same = DUTCH.comparable
        self.assertEqual(same("Drie plus vier is zeven."), same("3 + 4 = 7"))
        self.assertEqual(same("één"), same("een"))
        self.assertEqual(same("Drie kwart"), same("3/4"))
        self.assertNotEqual(same("Vijf"), same("Zes"))

    def test_indian_english_compares_spoken_maths_and_checks_voice_instructions(self) -> None:
        same = INDIAN_ENGLISH.comparable
        self.assertEqual(same("Twenty-four plus six equals thirty."), same("24 + 6 = 30"))
        self.assertEqual(same("Three quarters."), same("3/4"))
        self.assertEqual(same("One quarter."), same("1/4"))
        self.assertEqual(same("Ten minus two."), same("10 - 2"))
        self.assertNotEqual(same("10 - 2"), same("10 2"))
        self.assertEqual(same("Choose minus four."), same("Choose -4."))
        self.assertNotEqual(same("Choose -4."), same("Choose 4."))
        self.assertEqual(same("Choose minus point five."), same("Choose -.5."))
        self.assertNotEqual(same("Choose -.5."), same("Choose .5."))
        self.assertNotEqual(same("2.5"), same("2 5"))
        self.assertNotEqual(same("3/5"), same("3 5"))
        self.assertNotEqual(same("3/.5"), same("3 .5"))
        self.assertEqual(same("1,23,456"), same("123456"))
        self.assertNotEqual(same("4,5"), same("45"))
        self.assertNotEqual(same("one quarter"), same("one quarters"))
        self.assertNotEqual(same("Name the letter A."), same("Name the letter one."))
        self.assertNotEqual(same("forty-five"), same("fifty-four"))
        self.assertNotEqual(same("forty or five"), same("forty-five"))
        self.assertTrue(INDIAN_ENGLISH.voice_instruction.search("Speak slowly in Indian English."))
        self.assertTrue(INDIAN_ENGLISH.voice_instruction.search(INDIAN_ENGLISH.style))
        self.assertTrue(
            INDIAN_ENGLISH.voice_instruction.search(
                "Speak slowly in a gentle voice to a young child. Tap the answer."
            )
        )
        self.assertTrue(INDIAN_ENGLISH.voice_instruction.search("Speak gently. Tap the answer."))
        self.assertTrue(
            INDIAN_ENGLISH.voice_instruction.search("Read slowly and clearly. Tap the answer.")
        )
        for prompt in (
            "Tap the number with four tens.",
            "Say only the number in the tens place.",
            "Read the story in Indian English.",
            "Read the line in a soft voice.",
            "Say the answer in a clear voice.",
        ):
            with self.subTest(prompt=prompt):
                self.assertFalse(INDIAN_ENGLISH.voice_instruction.search(prompt))

    def test_voice_instructions_are_refused_in_each_language(self) -> None:
        self.assertTrue(DUTCH.voice_instruction.search("Spreek rustig, tegen een kind."))
        self.assertTrue(DUTCH.voice_instruction.search("Voor een kind van zes jaar"))
        self.assertFalse(DUTCH.voice_instruction.search("Tel de sterren. Tik op het getal."))
        self.assertTrue(FRENCH.voice_instruction.search("Parle doucement."))
        with tempfile.TemporaryDirectory() as directory:
            texts = {"hint": "Spreek duidelijk: tel verder."}
            try:
                read_aloud.use_language(DUTCH)
                with self.assertRaisesRegex(ReleaseError, "instruction to the voice"):
                    read_aloud.validate_request(texts, Path(directory) / "review")
            finally:
                read_aloud.use_language(FRENCH)

    def test_dutch_clips_are_generated_and_checked_with_the_dutch_style(self) -> None:
        self.assertEqual(read_aloud.settings(DUTCH)["style"], DUTCH.style)
        self.assertNotIn(read_aloud.settings(DUTCH), read_aloud.voice_settings(FRENCH))
        self.assertIn(read_aloud.settings(DUTCH), read_aloud.voice_settings(DUTCH))
        try:
            read_aloud.use_language(DUTCH)
            self.assertTrue(read_aloud.has_inner_pause("Voorbeeld: 3 en 2 is 5."))
            with tempfile.TemporaryDirectory() as directory:
                review = Path(directory)
                expected = {"sum": {"text": "3 + 4 = 7"}, "noise": {"text": "Tel verder."}}
                heard = {"sum": "Drie plus vier is zeven.", "noise": "Tel verder. [PROBLEEM: ruis]"}
                for key in expected:
                    (review / f"{key}.mp3").write_bytes(MP3_FRAME * 40)
                (review / "review.json").write_text(json.dumps(expected), encoding="utf-8")
                (review / "transcripts.json").write_text(
                    json.dumps(heard_records(heard)), encoding="utf-8"
                )
                self.assertEqual(read_aloud.transcribe(review), ["noise"])
        finally:
            read_aloud.use_language(FRENCH)

    def test_english_transcript_flags_only_the_problem_tag(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory)
            text = "Solve the problem."
            for key in ("clean", "noisy"):
                (review / f"{key}.mp3").write_bytes(MP3_FRAME * 40)
            (review / "review.json").write_text(
                json.dumps({key: {"text": text} for key in ("clean", "noisy")}),
                encoding="utf-8",
            )
            (review / "transcripts.json").write_text(
                json.dumps(heard_records({"clean": text, "noisy": text + " [PROBLEM: music]"})),
                encoding="utf-8",
            )
            try:
                read_aloud.use_language(INDIAN_ENGLISH)
                self.assertEqual(read_aloud.transcribe(review), ["noisy"])
            finally:
                read_aloud.use_language(FRENCH)

    @unittest.skipIf(
        os.environ.get("APPFORKIDS_FAST_TESTS") == "1",
        "skipped in fast test mode: checks every bundled MP3 across all apps",
    )
    def test_check_command_uses_the_app_language_and_audio(self) -> None:
        for app in ("petits-pas", "kleine-stapjes", "little-steps"):
            with self.subTest(app=app):
                result = subprocess.run(
                    [sys.executable, REPO / "scripts/read_aloud.py", "check", "--app", app],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
        audio = read_aloud.audio_dir("kleine-stapjes")
        self.assertEqual(audio, REPO / "app/src/kleineStapjes/assets/audio")
        manifest = json.loads((audio / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest), {"required", "clips"})


if __name__ == "__main__":
    unittest.main()
