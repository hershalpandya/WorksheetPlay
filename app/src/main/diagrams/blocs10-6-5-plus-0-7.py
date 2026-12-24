"""Calcul 4 : on échange une dizaine, question 4e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "6 rods and 5 cubes in orange, 0 rods and 7 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "72"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 5, row=10, added=(0, 0, 7)))
    base_ten(picture, 40, 640, 6, 5, row=10, added=(0, 0, 7))
    return picture
