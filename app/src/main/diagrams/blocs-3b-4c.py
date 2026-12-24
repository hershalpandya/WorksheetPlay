"""Calcul 3 : dizaines et unités, question 1a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 rods of ten and 4 loose cubes."
YEAR = "P2"
ANSWER = "3 dizaines et 4 unités"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 4, row=5))
    base_ten(picture, 40, 640, 3, 4, row=5)
    return picture
