"""Belgian numbers: said « septante » and « nonante », and compared as numbers up to 9999."""

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gemini_batch  # noqa: E402
import read_aloud  # noqa: E402
from language_packs.en import INDIAN_ENGLISH  # noqa: E402
from language_packs.fr import FRENCH  # noqa: E402
from language_packs.nl import DUTCH  # noqa: E402
from speech_engine import Heard  # noqa: E402


class SpokenNumbersTest(unittest.TestCase):
    def test_seventies_and_nineties_are_sent_to_the_voice_in_belgian_words(self) -> None:
        for text, spoken in (
            ("72 + 93", "septante-deux + nonante-trois"),
            (
                "Il y a 270 billes, puis 71.",
                "Il y a deux cent septante billes, puis septante et un.",
            ),
            ("70, 90, 91, 99", "septante, nonante, nonante et un, nonante-neuf"),
            ("293 et 879", "deux cent nonante-trois et huit cent septante-neuf"),
            ("1\u202f970 = 1090", "mille neuf cent septante = mille nonante"),
            ("2\u00a0072", "deux mille septante-deux"),
            (
                "Calcul 75\u00a0: 100 − 75 = 25.",
                "Calcul septante-cinq\u00a0: 100 − septante-cinq = 25.",
            ),
        ):
            with self.subTest(text=text):
                self.assertEqual(spoken, FRENCH.spoken_text(text))

    def test_other_numbers_times_decimals_and_fractions_stay_digits(self) -> None:
        for text in ("1000, 69, 80, 89, 100, 7 et 9", "10:30 et 1:75", "3,75 ou 0.99", "75/100"):
            self.assertEqual(text, FRENCH.spoken_text(text))

    def test_one_before_a_feminine_block_name_is_une(self) -> None:
        for text, spoken in (
            ("Ouvrir 1\u00a0barre", "Ouvrir une\u00a0barre"),
            ("1 dizaine et 1 unité", "une dizaine et une unité"),
            ("1 cube, 11 barres, 21 barres", "1 cube, 11 barres, 21 barres"),
        ):
            self.assertEqual(spoken, FRENCH.spoken_text(text))

    def test_other_languages_send_the_text_as_it_is(self) -> None:
        for language in (DUTCH, INDIAN_ENGLISH):
            self.assertEqual("72 + 93", language.spoken_text("72 + 93"))

    def test_live_and_batch_requests_send_the_words_and_save_the_digits(self) -> None:
        texts = {"one": "72"}
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory) / "review"
            with (
                patch.object(read_aloud, "api_key", return_value="paid-key"),
                patch.object(read_aloud, "mp3_encoder"),
                patch.object(gemini_batch, "upload", return_value="files/x") as upload,
                patch.object(gemini_batch, "submit", return_value="batches/x"),
                patch("sys.stdout", new_callable=io.StringIO),
                patch("sys.stderr", new_callable=io.StringIO),
            ):
                read_aloud.batch_submit(
                    texts, review, "gemini-3.8-flash-tts", max_budget_usd=1.0, language=FRENCH
                )
            sent = json.dumps(list(upload.call_args.args[2]), ensure_ascii=False)
            self.assertIn("septante-deux", sent)
            state = json.loads((review / "batch.json").read_text(encoding="utf-8"))
            self.assertIn('"72"', json.dumps(state))


class ComparedNumbersTest(unittest.TestCase):
    def test_words_and_digits_of_the_same_number_are_equal(self) -> None:
        for digits, words in (
            ("17", "dix-sept"),
            ("P1", "p un"),
            ("5:00", "cinq zéro zéro"),
            ("71", "septante et un"),
            ("71", "soixante et onze"),
            ("72", "septante-deux"),
            ("72", "soixante douze"),
            ("80", "quatre-vingts"),
            ("81", "quatre-vingt-une"),
            ("93", "nonante-trois"),
            ("93", "quatre-vingt-treize"),
            ("100", "cent"),
            ("101", "cent une"),
            ("293", "deux cent nonante-trois"),
            ("500", "cinq cents"),
            ("1000", "mille"),
            ("1\u202f000", "mille"),
            ("1\u00a0270", "mille deux cent septante"),
            ("9999", "neuf mille neuf cent nonante-neuf"),
            ("93 + 21", "nonante-trois plus vingt et un"),
        ):
            with self.subTest(words=words, digits=digits):
                self.assertEqual(FRENCH.comparable(digits), FRENCH.comparable(words))

    def test_symbols_equal_their_words_and_a_dropped_one_differs(self) -> None:
        for heard in ("Neuf moins cinq égale quatre.", "9 - 5 = 4", "9 \u2212 5 = 4"):
            self.assertEqual(
                FRENCH.comparable("9\u00a0\u2212\u00a05\u00a0=\u00a04"), FRENCH.comparable(heard)
            )
        self.assertNotEqual(FRENCH.comparable("\u22123"), FRENCH.comparable("trois"))
        self.assertEqual(FRENCH.comparable("\u22123"), FRENCH.comparable("-3"))
        self.assertEqual(FRENCH.comparable("vingt-deux"), FRENCH.comparable("22"))

    def test_other_numbers_differ(self) -> None:
        for text, heard in (("93", "nonante-deux"), ("270", "deux cent dix-sept"), ("80", "24")):
            self.assertNotEqual(FRENCH.comparable(text), FRENCH.comparable(heard))

    def test_separate_numbers_stay_separate(self) -> None:
        for text, heard in (
            ("40 + 30", "quarante plus trente"),
            ("5, 6, 7", "cinq, six, sept"),
            ("7 dizaines", "sept dizaines"),
            ("100, 200", "cent, deux cents"),
            ("100 200", "cent deux cents"),
            ("20, 1", "vingt, un"),
        ):
            with self.subTest(text=text):
                self.assertEqual(FRENCH.comparable(text), FRENCH.comparable(heard))
        self.assertNotEqual(FRENCH.comparable("5, 6"), FRENCH.comparable("56"))
        self.assertNotEqual(FRENCH.comparable("40 30"), FRENCH.comparable("4030"))


class HeardNumbersTest(unittest.TestCase):
    def verdict(self, text: str, heard: str) -> str | None:
        numbers = ((heard, "fr"),)
        return read_aloud.evaluate_language_check(
            text, Heard(text=heard, language="fr", numbers=numbers), FRENCH
        )

    def test_a_large_number_heard_as_another_fails(self) -> None:
        self.assertEqual("says 292 instead of 293", self.verdict("293", "deux cent nonante-deux"))
        self.assertEqual("says 1070 instead of 1090", self.verdict("1090", "mille septante"))
        self.assertIsNone(
            self.verdict("293 + 7 = 300", "deux cent nonante-trois plus sept égale trois cents")
        )
        self.assertIsNone(self.verdict("85", "quatre-vingt-cinq"))

    def test_a_missing_number_alone_is_not_a_finding(self) -> None:
        self.assertIsNone(FRENCH.changed_number("40 et 30", "quarante"))

    def test_soixante_dix_and_quatre_vingt_dix_fail(self) -> None:
        for text, heard, said in (
            ("72", "soixante-douze", "soixante douze"),
            ("70", "soixante-dix", "soixante dix"),
            ("293", "deux cent quatre-vingt-treize", "deux cent quatre vingt treize"),
        ):
            with self.subTest(text=text):
                self.assertEqual(f"says {said!r}, not the Belgian form", self.verdict(text, heard))
        self.assertIsNone(self.verdict("60, 10", "soixante, dix"))
        self.assertIsNone(self.verdict("80, 90", "quatre-vingts, nonante"))


if __name__ == "__main__":
    unittest.main()
