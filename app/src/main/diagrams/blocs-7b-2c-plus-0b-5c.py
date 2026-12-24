"""Calcul 3 : dizaines et unités, question 8e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 7 rods and 2 cubes in the first colour, 0 rods and 5 cubes in the second."
YEAR = "P2"
ANSWER = "77"


def draw() -> Picture:
    picture = Picture(base_ten_width(7, 2, added=(0, 0, 5), row=5))
    base_ten(picture, 40, 640, 7, 2, added=(0, 0, 5), row=5)
    return picture
