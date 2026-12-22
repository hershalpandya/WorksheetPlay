"""The sorting format: baskets, items to sort into them, and other sets of items."""

import copy
import json
import sys
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from game_format import AppVocabulary, validate_game  # noqa: E402
from jsonio import DataError  # noqa: E402
from worksheet_drafts import readable_key  # noqa: E402

P1 = REPO / "tests/fixtures/les-nombres-a-ranger.json"
P3 = REPO / "tests/fixtures/les-syllabes-a-ranger.json"


class SortingFormatTest(unittest.TestCase):
    def setUp(self) -> None:
        self.vocabulary = AppVocabulary.for_app("petits-pas")
        self.game: dict[str, Any] = json.loads(P1.read_text(encoding="utf-8"))

    def refused(self, game: dict[str, Any], message: str) -> None:
        with self.assertRaises(DataError) as raised:
            validate_game(game, "draft", self.vocabulary)
        self.assertIn(message, str(raised.exception))

    def changed(self, change: Any) -> dict[str, Any]:
        game = copy.deepcopy(self.game)
        change(game)
        return game

    def test_the_synthetic_examples_are_valid(self) -> None:
        for fixture in (P1, P3):
            with self.subTest(fixture=fixture.name):
                game = json.loads(fixture.read_text(encoding="utf-8"))
                self.assertEqual("sorting", validate_game(game, fixture, self.vocabulary)["type"])

    def test_sorting_needs_schema_2_baskets_and_items(self) -> None:
        self.refused(self.changed(lambda g: g.update(schemaVersion=1)), "unsupported field")
        self.refused(self.changed(lambda g: g.pop("baskets")), "missing field 'baskets'")
        self.refused(self.changed(lambda g: g.pop("items")), "missing field 'items'")
        self.refused(self.changed(lambda g: g.update(pairs=[])), "unsupported field 'pairs'")

    def test_two_or_three_baskets_with_distinct_labels(self) -> None:
        self.refused(self.changed(lambda g: g["baskets"].pop()), "two or three baskets")
        four = [{"label": str(n)} for n in range(4)]
        self.refused(self.changed(lambda g: g.update(baskets=four)), "two or three baskets")
        self.refused(
            self.changed(lambda g: g["baskets"][1].update(label=" moins de 5 ")),
            "distinct basket labels",
        )
        self.refused(self.changed(lambda g: g["baskets"][0].update(label=" ")), "label")

    def test_at_least_four_distinct_items_each_in_a_known_basket(self) -> None:
        self.refused(self.changed(lambda g: g["items"].pop()), "at least four items")
        self.refused(
            self.changed(lambda g: g["items"][0].update(basket="plus de 10")), "unknown basket"
        )
        self.refused(
            self.changed(lambda g: g["items"][1].update(text=" 2 ")), "distinct item texts"
        )
        self.refused(
            self.changed(lambda g: g["items"][0].update(retryFeedback="")), "retryFeedback"
        )
        self.refused(self.changed(lambda g: g["items"][0].update(extra="x")), "extra")

    def test_every_basket_receives_an_item(self) -> None:
        def all_small(game: dict[str, Any]) -> None:
            for item in game["items"]:
                item["basket"] = "moins de 5"

        self.refused(self.changed(all_small), "receives no item")

    def test_baskets_and_items_may_be_presented_with_symbols_clips_and_pictures(self) -> None:
        def presented(game: dict[str, Any]) -> None:
            game["baskets"][0]["presentation"] = {"label": {"symbol": "mathematics"}}
            game["baskets"][1]["picture"] = {"art": "planets/mars", "description": "Mars"}
            game["items"][0]["presentation"] = {
                "text": {"clip": "game-les-nombres-a-ranger-item-1"},
                "retryFeedback": {"clip": "game-les-nombres-a-ranger-retry-1"},
            }

        validate_game(self.changed(presented), "draft", self.vocabulary)
        self.refused(
            self.changed(
                lambda g: g["items"][0].update(presentation={"label": {"symbol": "game"}})
            ),
            "label",
        )

    def test_item_variations_have_as_many_different_items(self) -> None:
        other = [
            {**item, "text": text}
            for item, text in zip(self.game["items"], ("1", "8", "3", "6"), strict=True)
        ]
        validate_game(
            self.changed(lambda g: g.update(itemVariations=[other])), "d", self.vocabulary
        )
        self.refused(self.changed(lambda g: g.update(itemVariations=[])), "one to four sets")
        self.refused(
            self.changed(lambda g: g.update(itemVariations=[other[:3] + [other[0]]])),
            "distinct item texts",
        )
        self.refused(
            self.changed(lambda g: g.update(itemVariations=[[*other, {**other[0], "text": "9"}]])),
            "as many items",
        )
        sets = [
            [{**item, "text": f"{item['text']}{n}"} for item in self.game["items"]]
            for n in range(1, 6)
        ]
        validate_game(
            self.changed(lambda g: g.update(itemVariations=sets[:4])), "d", self.vocabulary
        )
        self.refused(self.changed(lambda g: g.update(itemVariations=sets)), "one to four sets")
        same = [{**item, "text": f" {item['text']} "} for item in reversed(self.game["items"])]
        self.refused(self.changed(lambda g: g.update(itemVariations=[same])), "different items")
        self.refused(
            json.loads(P3.read_text(encoding="utf-8")) | {"type": "matching"},
            "missing field 'pairs'",
        )

    def test_the_answer_key_lists_baskets_items_and_item_sets(self) -> None:
        key = readable_key(json.loads(P3.read_text(encoding="utf-8")))
        self.assertIn("## Baskets\n\n- 1 syllabe\n- 2 syllabes\n- 3 syllabes", key)
        self.assertIn("| chat | 1 syllabe |", key)
        self.assertIn("### Item set 2", key)
        self.assertIn("| domino | 3 syllabes |", key)


if __name__ == "__main__":
    unittest.main()
