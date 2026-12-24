"""Calcul 4 : on échange une dizaine, question 1c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "0 rods and 12 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "1 barre et 2 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 12, row=10))
    base_ten(picture, 40, 640, 0, 12, row=10)
    return picture
