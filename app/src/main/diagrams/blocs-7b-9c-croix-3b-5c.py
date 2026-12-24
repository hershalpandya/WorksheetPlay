"""Calcul 3 : dizaines et unités, question 11c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 79: 7 rods and 9 cubes, with 3 rods and 5 cubes crossed out."
YEAR = "P2"
ANSWER = "44"


def draw() -> Picture:
    picture = Picture(base_ten_width(7, 9, row=5))
    base_ten(picture, 40, 640, 7, 9, crossed=(0, 3, 5), row=5)
    return picture
