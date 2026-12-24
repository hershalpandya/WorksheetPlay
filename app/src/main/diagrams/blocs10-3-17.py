"""Calcul 4 : on échange une dizaine, question 7d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "3 rods and 17 loose cubes, cubes in rows of 10."
YEAR = "P2"
ANSWER = "Échanger 10 cubes"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 17, row=10))
    base_ten(picture, 40, 640, 3, 17, row=10)
    return picture
