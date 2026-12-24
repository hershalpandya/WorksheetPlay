"""Calcul 6 : les retenues en colonnes, question 11a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 146 in one colour and 127 in another."
YEAR = "P3"
ANSWER = "273"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 6, hundreds=1, added=(1, 2, 7), row=5))
    base_ten(picture, 40, 640, 4, 6, hundreds=1, added=(1, 2, 7), row=5)
    return picture
