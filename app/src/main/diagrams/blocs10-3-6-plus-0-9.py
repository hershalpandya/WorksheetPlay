"""Calcul 4 : on échange une dizaine, question 4b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "3 rods and 6 cubes in orange, 0 rods and 9 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "45"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 6, row=10, added=(0, 0, 9)))
    base_ten(picture, 40, 640, 3, 6, row=10, added=(0, 0, 9))
    return picture
