"""A game's completion screen shows its own message, or its app's default for its mechanic."""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from app_registry import registry  # noqa: E402
from app_strings import AppStrings  # noqa: E402
from game_format import completion_message  # noqa: E402

PETITS_PAS = AppStrings.load(registry().app("petits-pas"))


class CompletionMessageTest(unittest.TestCase):
    def test_a_game_with_its_own_message_shows_it(self) -> None:
        game = {"type": "matching", "completionMessage": "Bravo !"}
        self.assertEqual(completion_message(game, PETITS_PAS), "Bravo !")

    def test_a_game_without_one_shows_its_mechanic_default(self) -> None:
        # The strings as Petits Pas shows them, from app/src/petitsPas/res/values/strings.xml.
        expected = {
            "tap-to-choose": "Bravo, tu as répondu à toutes les questions.",
            "matching": "Bravo, tu as associé toutes les paires !",
            "sorting": "Bravo, tu as tout rangé !",
        }
        for mechanic, message in expected.items():
            with self.subTest(mechanic):
                self.assertEqual(completion_message({"type": mechanic}, PETITS_PAS), message)


if __name__ == "__main__":
    unittest.main()
