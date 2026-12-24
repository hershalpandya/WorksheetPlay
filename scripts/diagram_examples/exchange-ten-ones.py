"""Carrying: ten loose cubes make one rod."""

from clay import Picture
from diagram_shapes import exchange

ASKS = "Ten loose cubes in a ring, an arrow, one rod of ten."
YEAR = "P2"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(1200)
    exchange(picture, 600, 640)
    return picture
