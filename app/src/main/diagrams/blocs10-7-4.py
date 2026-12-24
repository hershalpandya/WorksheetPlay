"""Calcul 4 : on échange une dizaine, question 8e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "7 rods and 4 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "6 barres et 14 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(7, 4, row=10))
    base_ten(picture, 40, 640, 7, 4, row=10)
    return picture
