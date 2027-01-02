"""The `audioBased` mark: which definitions may carry it, and that a parent approves it."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from game_format import AppVocabulary, GameError, validate_game  # noqa: E402
from jsonio import DataError  # noqa: E402
from release import context_for, receipt, starter_games  # noqa: E402

# A schema 2 game of each app, and the app's grades before and from its fourth one.
APPS: dict[str, tuple[Path, tuple[str, ...], tuple[str, ...]]] = {
    "petits-pas": (
        REPO / "tests/fixtures/les-nombres-a-ranger.json",
        ("P1", "P2", "P3"),
        ("P4", "P5", "P6"),
    ),
    "proef-app": (
        REPO / "app/src/proefApp/assets/games/tel-en-koppel.json",
        ("Leerjaar 1", "Leerjaar 2", "Leerjaar 3"),
        ("Leerjaar 4", "Leerjaar 5", "Leerjaar 6"),
    ),
}
SCHEMA_1 = REPO / "tests/fixtures/les-jetons-a-reunir.json"


def load(path: Path, **changes: object) -> dict[str, Any]:
    game: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    game.update(changes)
    return game


class AudioBasedFormatTest(unittest.TestCase):
    def refusal(self, game: dict[str, Any], app: str) -> str:
        with self.assertRaises(DataError) as raised:
            validate_game(game, "draft", AppVocabulary.for_app(app))
        return str(raised.exception)

    def test_true_is_accepted_from_the_fourth_grade(self) -> None:
        for app, (path, _, upper) in APPS.items():
            for year in upper:
                with self.subTest(app=app, year=year):
                    game = load(path, year=year, audioBased=True)
                    accepted = validate_game(game, "draft", AppVocabulary.for_app(app))
                    self.assertIs(accepted["audioBased"], True)

    def test_true_is_refused_before_the_fourth_grade(self) -> None:
        for app, (path, lower, upper) in APPS.items():
            for year in lower:
                with self.subTest(app=app, year=year):
                    game = load(path, year=year, audioBased=True)
                    with self.assertRaises(GameError):
                        validate_game(game, "draft", AppVocabulary.for_app(app))
                    message = self.refusal(game, app)
                    self.assertIn("audioBased", message)
                    self.assertIn(f"only true, in schemaVersion 2, for {', '.join(upper)}", message)

    def test_only_the_json_value_true_is_accepted(self) -> None:
        path, _, upper = APPS["petits-pas"]
        for value in (1, "true", False, None):
            with self.subTest(value=value):
                game = load(path, year=upper[0], audioBased=value)
                with self.assertRaises(GameError):
                    validate_game(game, "draft", AppVocabulary.for_app("petits-pas"))
                message = self.refusal(game, "petits-pas")
                self.assertIn("audioBased", message)
                self.assertIn("only true", message)

    def test_schema_1_cannot_carry_it(self) -> None:
        game = load(SCHEMA_1, year="P4", audioBased=True)
        self.assertIn("audioBased", self.refusal(game, "petits-pas"))


class AudioBasedApprovalTest(unittest.TestCase):
    def test_adding_it_needs_a_new_approval(self) -> None:
        game = load(APPS["petits-pas"][0], year="P4")
        marked = {**game, "audioBased": True}
        with tempfile.TemporaryDirectory() as directory:
            starter = Path(directory)
            shutil.copyfile(APPS["petits-pas"][0], starter / "game.json")
            (starter / "catalogue.json").write_text('{"games": ["game.json"]}', encoding="utf-8")
            (starter / "approvals.json").write_text(
                json.dumps({game["id"]: receipt(game)["sha256"]}), encoding="utf-8"
            )
            context = context_for("petits-pas", starter)
            (starter / "game.json").write_text(json.dumps(game), encoding="utf-8")
            self.assertEqual([game["id"]], list(starter_games(context)))

            (starter / "game.json").write_text(json.dumps(marked), encoding="utf-8")
            with self.assertRaisesRegex(DataError, "restore the approved starter"):
                starter_games(context)


if __name__ == "__main__":
    unittest.main()
