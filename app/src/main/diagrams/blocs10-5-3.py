"""Calcul 4 : on échange une dizaine, question 8c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "5 rods and 3 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "4 barres et 13 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 3, row=10))
    base_ten(picture, 40, 640, 5, 3, row=10)
    return picture
