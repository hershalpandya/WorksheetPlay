"""Calcul 6 : les retenues en colonnes, question 11e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 164 in one colour and 218 in another."
YEAR = "P3"
ANSWER = "382"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 4, hundreds=1, added=(2, 1, 8), row=5))
    base_ten(picture, 40, 640, 6, 4, hundreds=1, added=(2, 1, 8), row=5)
    return picture
