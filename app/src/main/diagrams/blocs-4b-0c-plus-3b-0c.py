"""Calcul 3 : dizaines et unités, question 6b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 4 rods and 0 cubes in the first colour, 3 rods and 0 cubes in the second."
YEAR = "P2"
ANSWER = "70"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 0, added=(0, 3, 0), row=5))
    base_ten(picture, 40, 640, 4, 0, added=(0, 3, 0), row=5)
    return picture
