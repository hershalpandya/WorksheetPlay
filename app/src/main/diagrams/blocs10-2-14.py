"""Calcul 4 : on échange une dizaine, question 2a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 14 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "34"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 14, row=10))
    base_ten(picture, 40, 640, 2, 14, row=10)
    return picture
