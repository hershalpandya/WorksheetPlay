import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import languages  # noqa: E402
from app_registry import registry  # noqa: E402
from language_packs.en import LANGUAGE as ENGLISH  # noqa: E402
from language_packs.nl import LANGUAGE as DUTCH  # noqa: E402

FRENCH_QUESTION = {"prompt": "Combien d’étoiles ?"}
DUTCH_QUESTION = {"prompt": "Hoeveel sterren?"}


class DutchTypographyTest(unittest.TestCase):
    def test_dutch_text_passes_and_a_blank_is_not_punctuation(self) -> None:
        game = {
            "prompt": "Welk getal ontbreekt?",
            "visualRows": ["4 + ? = 9", "? + 3 = 10"],
            "workedExample": "Voorbeeld: 3 en 2 is samen 5.",
            "retryFeedback": "Tel de auto’s nog eens! Zeg “samen”.",
        }
        self.assertEqual(DUTCH.typography_findings(game), [])

    def test_french_habits_are_reported(self) -> None:
        for text, message in (
            ("Hoeveel sterren ?", "space before ?"),
            ("Voorbeeld : 3 en 2", "space before :"),
            ("Goed zo !", "space before !"),
            ("Zeg « samen ».", "instead of «"),
            ("auto's", "apostrophe"),
            ('Zeg "samen".', 'instead of "'),
        ):
            with self.subTest(text=text):
                found = DUTCH.typography_findings({"prompt": text})
                self.assertTrue(found)
                self.assertIn(message, found[0])


class LanguageTest(unittest.TestCase):
    def test_a_parent_may_name_a_language_or_give_its_code(self) -> None:
        for text, code in (("Nederlands", "nl"), ("vlaams", "nl"), ("FR", "fr"), ("anglais", "en")):
            with self.subTest(text=text):
                self.assertEqual(languages.named(text), code)
        self.assertIsNone(languages.named("klingon"))

    def test_each_app_finds_its_voice_from_its_locale(self) -> None:
        self.assertEqual(languages.speech_for_app("proef-app").locale, "nl-BE")
        self.assertEqual(ENGLISH.speech_for("en-IN").locale, "en-IN")


class AppTypographyTest(unittest.TestCase):
    def test_each_app_is_checked_in_its_own_language(self) -> None:
        petits_pas = registry().app("petits-pas")
        proef_app = registry().app("proef-app")
        self.assertIsNone(languages.typography_failure(petits_pas, FRENCH_QUESTION))
        self.assertIsNone(languages.typography_failure(proef_app, DUTCH_QUESTION))
        french_problem = languages.typography_failure(petits_pas, DUTCH_QUESTION)
        self.assertIsNotNone(french_problem)
        self.assertIn("fr-BE typography", str(french_problem))
        self.assertIn(
            "nl-BE typography", str(languages.typography_failure(proef_app, FRENCH_QUESTION))
        )

    def test_english_text_uses_english_punctuation(self) -> None:
        self.assertEqual(ENGLISH.typography_findings({"prompt": "How many tens?"}), [])
        self.assertTrue(ENGLISH.typography_findings({"prompt": "How many tens ?"}))


if __name__ == "__main__":
    unittest.main()
