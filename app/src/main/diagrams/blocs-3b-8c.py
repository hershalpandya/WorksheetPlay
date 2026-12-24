"""Calcul 3 : dizaines et unités, question 2e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 rods of ten and 8 loose cubes."
YEAR = "P2"
ANSWER = "38"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 8, row=5))
    base_ten(picture, 40, 640, 3, 8, row=5)
    return picture
