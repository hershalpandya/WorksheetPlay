"""Calcul 3 : dizaines et unités, question 6c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 2 rods and 0 cubes in the first colour, 6 rods and 0 cubes in the second."
YEAR = "P2"
ANSWER = "80"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 0, added=(0, 6, 0), row=5))
    base_ten(picture, 40, 640, 2, 0, added=(0, 6, 0), row=5)
    return picture
