"""Calcul 3 : dizaines et unités, question 1d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 rods of ten and 3 loose cubes."
YEAR = "P2"
ANSWER = "4 dizaines et 3 unités"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 3, row=5))
    base_ten(picture, 40, 640, 4, 3, row=5)
    return picture
