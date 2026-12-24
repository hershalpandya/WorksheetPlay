"""Calcul 3 : dizaines et unités, question 7a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 3 rods and 5 cubes in the first colour, 2 rods and 0 cubes in the second."
YEAR = "P2"
ANSWER = "55"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 5, added=(0, 2, 0), row=5))
    base_ten(picture, 40, 640, 3, 5, added=(0, 2, 0), row=5)
    return picture
