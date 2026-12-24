"""Calcul 4 : on échange une dizaine, question 4c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "5 rods and 8 cubes in orange, 0 rods and 4 cubes in blue, cubes in rows of 10."
YEAR = "P2"
ANSWER = "62"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 8, row=10, added=(0, 0, 4)))
    base_ten(picture, 40, 640, 5, 8, row=10, added=(0, 0, 4))
    return picture
