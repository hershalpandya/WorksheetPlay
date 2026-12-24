"""Calcul 4 : on échange une dizaine, question 5d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "1 rods and 9 cubes in orange, 5 rods and 4 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "73"


def draw() -> Picture:
    picture = Picture(base_ten_width(1, 9, row=10, added=(0, 5, 4)))
    base_ten(picture, 40, 640, 1, 9, row=10, added=(0, 5, 4))
    return picture
