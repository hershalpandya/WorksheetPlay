"""Calcul 4 : on échange une dizaine, question 2c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "4 rods and 12 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "52"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 12, row=10))
    base_ten(picture, 40, 640, 4, 12, row=10)
    return picture
