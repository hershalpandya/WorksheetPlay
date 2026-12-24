"""Calcul 3 : dizaines et unités, question 2b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 rods of ten and 5 loose cubes."
YEAR = "P2"
ANSWER = "25"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 5, row=5))
    base_ten(picture, 40, 640, 2, 5, row=5)
    return picture
