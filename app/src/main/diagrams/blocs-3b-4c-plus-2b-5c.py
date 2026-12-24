"""Calcul 3 : dizaines et unités, question 9a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks in two colours: 3 rods and 4 cubes in the first colour, 2 rods and 5 cubes in the second."
YEAR = "P2"
ANSWER = "59"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 4, added=(0, 2, 5), row=5))
    base_ten(picture, 40, 640, 3, 4, added=(0, 2, 5), row=5)
    return picture
