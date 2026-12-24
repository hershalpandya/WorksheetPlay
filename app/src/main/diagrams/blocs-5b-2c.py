"""Calcul 3 : dizaines et unités, question 1b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 5 rods of ten and 2 loose cubes."
YEAR = "P2"
ANSWER = "5 dizaines et 2 unités"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 2, row=5))
    base_ten(picture, 40, 640, 5, 2, row=5)
    return picture
