"""Calcul 4 : on échange une dizaine, question 4a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "4 rods and 7 cubes in orange, 0 rods and 6 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "53"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 7, row=10, added=(0, 0, 6)))
    base_ten(picture, 40, 640, 4, 7, row=10, added=(0, 0, 6))
    return picture
