"""Calcul 3 : dizaines et unités, question 11a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 57: 5 rods and 7 cubes, with 2 rods and 3 cubes crossed out."
YEAR = "P2"
ANSWER = "34"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 7, row=5))
    base_ten(picture, 40, 640, 5, 7, crossed=(0, 2, 3), row=5)
    return picture
