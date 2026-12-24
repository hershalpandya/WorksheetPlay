"""Calcul 4 : on échange une dizaine, question 12b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "3 rods and 5 cubes in orange, 2 rods and 8 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "63"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 5, row=10, added=(0, 2, 8)))
    base_ten(picture, 40, 640, 3, 5, row=10, added=(0, 2, 8))
    return picture
