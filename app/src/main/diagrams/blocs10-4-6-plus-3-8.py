"""Calcul 4 : on échange une dizaine, question 5c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "4 rods and 6 cubes in orange, 3 rods and 8 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "84"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 6, row=10, added=(0, 3, 8)))
    base_ten(picture, 40, 640, 4, 6, row=10, added=(0, 3, 8))
    return picture
