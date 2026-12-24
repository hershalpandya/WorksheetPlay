"""Calcul 4 : on échange une dizaine, question 11b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 53 a jump of −3 to 50, then −3 to a number written ?."
YEAR = "P2"
ANSWER = "47"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 40, 57, step=10, minor=1, labels=(40, 50, 53), unknown=(47,), jumps=((53, 50, "−3"), (50, 47, "−3")), mark=53)
    return picture
