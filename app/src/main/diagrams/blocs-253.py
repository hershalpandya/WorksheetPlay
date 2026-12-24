"""Calcul 6 : les retenues en colonnes, question 11b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 253."
YEAR = "P3"
ANSWER = "125"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 3, hundreds=2, row=5))
    base_ten(picture, 40, 640, 5, 3, hundreds=2, row=5)
    return picture
