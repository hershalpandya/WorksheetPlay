"""Telling which picture a screenshot shows, on drawings made here."""

import json
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from app_registry import registry  # noqa: E402
from picture_match import match  # noqa: E402
from play_games import ART, question_forms, told_apart_by_picture  # noqa: E402

PANEL = (100, 50, 500, 290)


def drawing(shape: str) -> Image.Image:
    image = Image.new("RGBA", (300, 200), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if shape == "disc":
        draw.ellipse((60, 20, 220, 180), fill="#2060c0")
    elif shape == "bar":
        draw.rectangle((20, 20, 60, 180), fill="#c02020")
        draw.rectangle((20, 140, 280, 180), fill="#202020")
    else:
        draw.polygon([(150, 10), (290, 190), (10, 190)], fill="#20a040")
    return image


def screen(picture: Image.Image | None) -> Image.Image:
    """A screen with the picture, smaller, in its panel; the page around it has another colour."""
    image = Image.new("RGB", (800, 400), "#804020")
    ImageDraw.Draw(image).rectangle(PANEL, fill="#fdefdc")
    if picture is not None:
        small = picture.copy()
        small.thumbnail((240, 160))
        image.paste(small, (180, 90), small)
    return image


class PictureMatchTest(unittest.TestCase):
    def test_finds_the_picture_whatever_its_place_and_size(self) -> None:
        shapes = [drawing("disc"), drawing("bar"), drawing("triangle")]
        for index, shape in enumerate(shapes):
            with self.subTest(shape=index):
                self.assertEqual(index, match(screen(shape), PANEL, shapes))

    def test_finds_nothing_for_another_picture_or_an_empty_panel(self) -> None:
        others = [drawing("bar"), drawing("triangle")]
        self.assertIsNone(match(screen(drawing("disc")), PANEL, others))
        self.assertIsNone(match(screen(None), PANEL, others))

    def test_tells_apart_the_art_of_every_question_with_equal_words(self) -> None:
        checked = 0
        for path in sorted((registry().app("petits-pas").assets / "games").glob("*.json")):
            game = json.loads(path.read_text(encoding="utf-8"))
            if game.get("type") != "tap-to-choose":
                continue
            for number in range(1, len(game["questions"]) + 1):
                forms = question_forms(game, number)
                for first in range(len(forms)):
                    same = [
                        (number, other)
                        for other in range(len(forms))
                        if told_apart_by_picture(game, [(number, first), (number, other)])
                    ]
                    if not same:
                        continue
                    group = [(number, first), *same]
                    arts = [forms[index]["picture"]["art"] for _, index in group]
                    pictures = [Image.open(ART / f"{art}.webp").convert("RGBA") for art in arts]
                    with self.subTest(game=game["id"], question=number, picture=arts[0]):
                        self.assertEqual(0, match(screen(pictures[0]), PANEL, pictures))
                        checked += 1
        self.assertGreater(checked, 0)

    def test_does_not_choose_between_equal_pictures(self) -> None:
        self.assertIsNone(match(screen(drawing("disc")), PANEL, [drawing("disc")] * 2))


if __name__ == "__main__":
    unittest.main()
