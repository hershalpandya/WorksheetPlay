"""Calcul 4 : on échange une dizaine, question 2e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "6 rods and 13 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "73"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 13, row=10))
    base_ten(picture, 40, 640, 6, 13, row=10)
    return picture
