"""Calcul 4 : on échange une dizaine, question 8a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "3 rods and 2 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "2 barres et 12 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 2, row=10))
    base_ten(picture, 40, 640, 3, 2, row=10)
    return picture
