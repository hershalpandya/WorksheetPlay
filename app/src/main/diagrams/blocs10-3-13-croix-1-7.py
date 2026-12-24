"""Calcul 4 : on échange une dizaine, question 10a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "3 rods and 13 cubes; 1 rod(s) and 7 cubes are crossed out."
YEAR = "P2"
ANSWER = "26"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 13, row=10))
    base_ten(picture, 40, 640, 3, 13, row=10, crossed=(0, 1, 7))
    return picture
