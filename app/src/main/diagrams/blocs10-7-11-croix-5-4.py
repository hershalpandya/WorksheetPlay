"""Calcul 4 : on échange une dizaine, question 10d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "7 rods and 11 cubes; 5 rod(s) and 4 cubes are crossed out."
YEAR = "P2"
ANSWER = "27"


def draw() -> Picture:
    picture = Picture(base_ten_width(7, 11, row=10))
    base_ten(picture, 40, 640, 7, 11, row=10, crossed=(0, 5, 4))
    return picture
