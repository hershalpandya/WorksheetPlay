"""Calcul 4 : on échange une dizaine, question 5b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "3 rods and 7 cubes in orange, 2 rods and 6 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "63"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 7, row=10, added=(0, 2, 6)))
    base_ten(picture, 40, 640, 3, 7, row=10, added=(0, 2, 6))
    return picture
