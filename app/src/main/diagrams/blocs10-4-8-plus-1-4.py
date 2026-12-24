"""Calcul 4 : on échange une dizaine, question 12c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "4 rods and 8 cubes in orange, 1 rods and 4 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "62"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 8, row=10, added=(0, 1, 4)))
    base_ten(picture, 40, 640, 4, 8, row=10, added=(0, 1, 4))
    return picture
