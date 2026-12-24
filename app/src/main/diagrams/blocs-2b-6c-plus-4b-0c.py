"""Calcul 3 : dizaines et unités, question 7c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 2 rods and 6 cubes in the first colour, 4 rods and 0 cubes in the second."
YEAR = "P2"
ANSWER = "66"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 6, added=(0, 4, 0), row=5))
    base_ten(picture, 40, 640, 2, 6, added=(0, 4, 0), row=5)
    return picture
