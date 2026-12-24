"""Calcul 6 : les retenues en colonnes, question 11d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 342."
YEAR = "P3"
ANSWER = "215"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 2, hundreds=3, row=5))
    base_ten(picture, 40, 640, 4, 2, hundreds=3, row=5)
    return picture
