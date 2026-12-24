"""Calcul 4 : on échange une dizaine, question 6b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 27 a jump of +3 to 30, then +3 to a number written ?."
YEAR = "P2"
ANSWER = "33"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 25, 40, step=10, minor=1, labels=(25, 27, 30), unknown=(33,), jumps=((27, 30, "+3"), (30, 33, "+3")), mark=27)
    return picture
