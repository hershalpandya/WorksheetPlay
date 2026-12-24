"""Calcul 6 : les retenues en colonnes, question 11c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 238 in one colour and 125 in another."
YEAR = "P3"
ANSWER = "363"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 8, hundreds=2, added=(1, 2, 5), row=5))
    base_ten(picture, 40, 640, 3, 8, hundreds=2, added=(1, 2, 5), row=5)
    return picture
