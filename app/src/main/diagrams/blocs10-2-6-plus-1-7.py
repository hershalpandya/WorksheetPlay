"""Calcul 4 : on échange une dizaine, question 12a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 6 cubes in orange, 1 rods and 7 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "43"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 6, row=10, added=(0, 1, 7)))
    base_ten(picture, 40, 640, 2, 6, row=10, added=(0, 1, 7))
    return picture
