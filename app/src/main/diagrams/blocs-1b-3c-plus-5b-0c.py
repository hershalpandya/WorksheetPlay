"""Calcul 3 : dizaines et unités, question 7e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 1 rods and 3 cubes in the first colour, 5 rods and 0 cubes in the second."
YEAR = "P2"
ANSWER = "63"


def draw() -> Picture:
    picture = Picture(base_ten_width(1, 3, added=(0, 5, 0), row=5))
    base_ten(picture, 40, 640, 1, 3, added=(0, 5, 0), row=5)
    return picture
