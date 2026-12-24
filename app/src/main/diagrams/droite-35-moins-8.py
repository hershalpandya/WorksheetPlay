"""Calcul 4 : on échange une dizaine, question 11d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 35 a jump of −5 to 30, then −3 to a number written ?."
YEAR = "P2"
ANSWER = "27"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 20, 37, step=10, minor=1, labels=(20, 30, 35), unknown=(27,), jumps=((35, 30, "−5"), (30, 27, "−3")), mark=35)
    return picture
