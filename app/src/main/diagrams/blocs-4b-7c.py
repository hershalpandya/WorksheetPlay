"""Calcul 3 : dizaines et unités, question 2a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 rods of ten and 7 loose cubes."
YEAR = "P2"
ANSWER = "47"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 7, row=5))
    base_ten(picture, 40, 640, 4, 7, row=5)
    return picture
