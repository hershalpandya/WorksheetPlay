"""Calcul 4 : on échange une dizaine, question 1d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "0 rods and 17 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "1 barre et 7 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 17, row=10))
    base_ten(picture, 40, 640, 0, 17, row=10)
    return picture
