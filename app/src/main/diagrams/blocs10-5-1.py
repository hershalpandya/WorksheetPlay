"""Calcul 4 : on échange une dizaine, question 12e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "5 rods and 1 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "25"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 1, row=10))
    base_ten(picture, 40, 640, 5, 1, row=10)
    return picture
