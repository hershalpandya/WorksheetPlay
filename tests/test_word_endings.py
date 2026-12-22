"""Endings such as « -eau » are spelled out for the voice and must be heard letter by letter."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import read_aloud  # noqa: E402
from audio_clip import too_long  # noqa: E402
from language_packs.fr import FRENCH  # noqa: E402
from speech_engine import Heard  # noqa: E402
from word_endings import spell_endings, unspelled_ending  # noqa: E402

CANAL = "Oui\u202f! Tu as trouvé la fin\u00a0: des canaux. Ici, -al devient -aux."


class SpellEndingsTest(unittest.TestCase):
    def test_letters_are_said_apart_and_the_sentence_goes_on_after_a_pause(self) -> None:
        self.assertEqual("Ici, A, L, devient A, U, X.", spell_endings("Ici, -al devient -aux."))
        self.assertEqual("Vois-tu E, A, U\u202f?", spell_endings("Vois-tu -eau\u202f?"))

    def test_other_hyphens_and_single_letters_stay(self) -> None:
        for text in ("Va-t-il au rez-de-chaussée ?", "la fin : -d, donc", "3 - 2", "Regarde-les"):
            self.assertEqual(text, spell_endings(text))

    def test_a_text_with_an_ending_is_recorded_alone(self) -> None:
        self.assertTrue(read_aloud.must_send_alone("Le mot finit par -eau", FRENCH))

    def test_spelled_letters_get_time_and_the_guard_still_holds(self) -> None:
        for text in (CANAL, spell_endings(CANAL)):
            self.assertFalse(too_long(text, 12.0))
            self.assertTrue(too_long(text, 15.0))
        self.assertTrue(too_long("Oui, tu as trouvé la fin des canaux.", 11.0))


class HeardEndingsTest(unittest.TestCase):
    def test_letters_heard_apart_or_in_capitals_pass(self) -> None:
        for heard in (
            "ici a l devient a u x",
            "Ici, A-L devient A-U-X.",
            "Ici AL devient AUX",
        ):
            self.assertIsNone(unspelled_ending(CANAL, heard))

    def test_an_ending_said_as_a_sound_or_cut_short_fails(self) -> None:
        self.assertEqual("-al", unspelled_ending(CANAL, "ici al devient haut"))
        self.assertEqual("-aux", unspelled_ending(CANAL, "ici a l devient eau"))
        self.assertEqual(
            "-eu", unspelled_ending("après -eau et après -eu", "après e a u et après e")
        )

    def test_eau_is_not_accepted_for_au(self) -> None:
        self.assertEqual("-au", unspelled_ending("Regarde la fin : -au.", "la fin e a u"))
        self.assertIsNone(unspelled_ending("après -eau, après -au", "après e a u après a u"))

    def test_the_language_check_refuses_an_ending_that_is_not_spelled(self) -> None:
        def verdict(heard: str) -> str | None:
            return read_aloud.evaluate_language_check(
                CANAL, Heard(text=heard, language="fr"), FRENCH
            )

        said = "Oui, tu as trouvé la fin des canaux. Ici, "
        self.assertIsNone(verdict(said + "a l devient a u x."))
        self.assertEqual("does not spell out '-al'", verdict(said + "al devient haut."))


if __name__ == "__main__":
    unittest.main()
