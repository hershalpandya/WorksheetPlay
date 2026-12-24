"""Calcul 4 : on échange une dizaine, question 11c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 64 a jump of −4 to 60, then −3 to a number written ?."
YEAR = "P2"
ANSWER = "57"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 50, 67, step=10, minor=1, labels=(50, 60, 64), unknown=(57,), jumps=((64, 60, "−4"), (60, 57, "−3")), mark=64)
    return picture
