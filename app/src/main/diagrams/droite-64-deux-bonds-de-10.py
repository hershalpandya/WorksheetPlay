"""Calcul 3 : dizaines et unités, question 10e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 60 to 90: two jumps of +10 from 64 end on a number written ?."
YEAR = "P2"
ANSWER = "84"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 60, 90, step=10, minor=1, unknown=(84,), jumps=((64, 74, "+10"), (74, 84, "+10")), labels=(60, 64, 90), mark=64)
    return picture
