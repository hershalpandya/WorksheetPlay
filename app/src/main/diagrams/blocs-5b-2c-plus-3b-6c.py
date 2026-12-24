"""Calcul 3 : dizaines et unités, question 9b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 5 rods and 2 cubes in the first colour, 3 rods and 6 cubes in the second."
YEAR = "P2"
ANSWER = "88"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 2, added=(0, 3, 6), row=5))
    base_ten(picture, 40, 640, 5, 2, added=(0, 3, 6), row=5)
    return picture
