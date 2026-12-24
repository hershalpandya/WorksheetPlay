"""Calcul 4 : on échange une dizaine, question 10b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "4 rods and 12 cubes; 2 rod(s) and 4 cubes are crossed out."
YEAR = "P2"
ANSWER = "28"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 12, row=10))
    base_ten(picture, 40, 640, 4, 12, row=10, crossed=(0, 2, 4))
    return picture
