"""Calcul 3 : dizaines et unités, question 8c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 3 rods and 1 cubes in the first colour, 0 rods and 6 cubes in the second."
YEAR = "P2"
ANSWER = "37"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 1, added=(0, 0, 6), row=5))
    base_ten(picture, 40, 640, 3, 1, added=(0, 0, 6), row=5)
    return picture
