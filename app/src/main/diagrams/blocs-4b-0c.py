"""Calcul 3 : dizaines et unités, question 4b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 rods of ten and 0 loose cubes."
YEAR = "P2"
ANSWER = "40"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 0, row=5))
    base_ten(picture, 40, 640, 4, 0, row=5)
    return picture
