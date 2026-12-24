"""Calcul 4 : on échange une dizaine, question 10e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 14 cubes; 1 rod(s) and 5 cubes are crossed out."
YEAR = "P2"
ANSWER = "19"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 14, row=10))
    base_ten(picture, 40, 640, 2, 14, row=10, crossed=(0, 1, 5))
    return picture
