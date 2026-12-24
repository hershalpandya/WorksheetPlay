"""Calcul 3 : dizaines et unités, question 9e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 6 rods and 3 cubes in the first colour, 1 rods and 4 cubes in the second."
YEAR = "P2"
ANSWER = "77"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 3, added=(0, 1, 4), row=5))
    base_ten(picture, 40, 640, 6, 3, added=(0, 1, 4), row=5)
    return picture
