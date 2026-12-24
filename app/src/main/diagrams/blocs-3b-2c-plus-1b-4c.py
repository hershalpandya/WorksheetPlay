"""Calcul 3 : dizaines et unités, question 12a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 3 rods and 2 cubes in the first colour, 1 rods and 4 cubes in the second."
YEAR = "P2"
ANSWER = "46"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 2, added=(0, 1, 4), row=5))
    base_ten(picture, 40, 640, 3, 2, added=(0, 1, 4), row=5)
    return picture
