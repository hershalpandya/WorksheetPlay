"""Calcul 4 : on échange une dizaine, question 4d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 9 cubes in orange, 0 rods and 5 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "34"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 9, row=10, added=(0, 0, 5)))
    base_ten(picture, 40, 640, 2, 9, row=10, added=(0, 0, 5))
    return picture
