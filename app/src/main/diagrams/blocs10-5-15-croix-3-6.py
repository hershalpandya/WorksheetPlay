"""Calcul 4 : on échange une dizaine, question 10c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "5 rods and 15 cubes; 3 rod(s) and 6 cubes are crossed out."
YEAR = "P2"
ANSWER = "29"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 15, row=10))
    base_ten(picture, 40, 640, 5, 15, row=10, crossed=(0, 3, 6))
    return picture
