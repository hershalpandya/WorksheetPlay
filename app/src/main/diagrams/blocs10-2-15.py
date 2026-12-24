"""Calcul 4 : on échange une dizaine, question 7b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 15 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "Échanger 10 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 15, row=10))
    base_ten(picture, 40, 640, 2, 15, row=10)
    return picture
