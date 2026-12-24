"""Calcul 3 : dizaines et unités, question 2d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 6 rods of ten and 2 loose cubes."
YEAR = "P2"
ANSWER = "62"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 2, row=5))
    base_ten(picture, 40, 640, 6, 2, row=5)
    return picture
