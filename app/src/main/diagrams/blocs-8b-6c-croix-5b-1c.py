"""Calcul 3 : dizaines et unités, question 11d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 86: 8 rods and 6 cubes, with 5 rods and 1 cubes crossed out."
YEAR = "P2"
ANSWER = "35"


def draw() -> Picture:
    picture = Picture(base_ten_width(8, 6, row=5))
    base_ten(picture, 40, 640, 8, 6, crossed=(0, 5, 1), row=5)
    return picture
