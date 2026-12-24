"""Borrowing: one rod is changed for ten loose cubes."""

from clay import Picture
from diagram_shapes import exchange

ASKS = "One rod of ten, an arrow, ten loose cubes in a ring."
YEAR = "P2"
ANSWER = "10 cubes"


def draw() -> Picture:
    picture = Picture(1200)
    exchange(picture, 600, 640, reverse=True)
    return picture
