"""Calcul 3 : dizaines et unités, question 12c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 2 rods and 5 cubes in the first colour, 4 rods and 3 cubes in the second."
YEAR = "P2"
ANSWER = "68"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 5, added=(0, 4, 3), row=5))
    base_ten(picture, 40, 640, 2, 5, added=(0, 4, 3), row=5)
    return picture
