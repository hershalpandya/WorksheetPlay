"""Calcul 4 : on échange une dizaine, question 5e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 7 cubes in orange, 4 rods and 5 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "72"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 7, row=10, added=(0, 4, 5)))
    base_ten(picture, 40, 640, 2, 7, row=10, added=(0, 4, 5))
    return picture
