"""Calcul 3 : dizaines et unités, question 12b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 67: 6 rods and 7 cubes, with 3 rods and 4 cubes crossed out."
YEAR = "P2"
ANSWER = "33"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 7, row=5))
    base_ten(picture, 40, 640, 6, 7, crossed=(0, 3, 4), row=5)
    return picture
