"""Calcul 3 : dizaines et unités, question 11b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 68: 6 rods and 8 cubes, with 4 rods and 2 cubes crossed out."
YEAR = "P2"
ANSWER = "26"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 8, row=5))
    base_ten(picture, 40, 640, 6, 8, crossed=(0, 4, 2), row=5)
    return picture
