"""Eighteen loose cubes in rows of ten, ready to be exchanged."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "2 rods and 18 loose cubes, the cubes in rows of 10. Which number is it?"
YEAR = "P2"
ANSWER = "38"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 18, row=10))
    base_ten(picture, 40, 640, 2, 18, row=10)
    return picture
