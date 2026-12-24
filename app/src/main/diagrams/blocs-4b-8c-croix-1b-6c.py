"""Calcul 3 : dizaines et unités, question 11e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 48: 4 rods and 8 cubes, with 1 rods and 6 cubes crossed out."
YEAR = "P2"
ANSWER = "32"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 8, row=5))
    base_ten(picture, 40, 640, 4, 8, crossed=(0, 1, 6), row=5)
    return picture
