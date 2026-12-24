"""Calcul 3 : dizaines et unités, question 1c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 rods of ten and 6 loose cubes."
YEAR = "P2"
ANSWER = "2 dizaines et 6 unités"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 6, row=5))
    base_ten(picture, 40, 640, 2, 6, row=5)
    return picture
