"""Calcul 3 : dizaines et unités, question 9c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 4 rods and 1 cubes in the first colour, 2 rods and 7 cubes in the second."
YEAR = "P2"
ANSWER = "68"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 1, added=(0, 2, 7), row=5))
    base_ten(picture, 40, 640, 4, 1, added=(0, 2, 7), row=5)
    return picture
