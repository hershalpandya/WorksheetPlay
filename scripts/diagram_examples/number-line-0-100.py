"""Jumps of ten on a line from 0 to 100."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 100 in tens: two jumps of +10 from 35, with a short tick every 5."
YEAR = "P2"
ANSWER = "55"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(
        picture, 0, 100, step=10, minor=5, jumps=((35, 45, "+10"), (45, 55, "+10")), mark=35
    )
    return picture
