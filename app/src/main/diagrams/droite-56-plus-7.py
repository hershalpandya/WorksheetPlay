"""Calcul 4 : on échange une dizaine, question 6c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 56 a jump of +4 to 60, then +3 to a number written ?."
YEAR = "P2"
ANSWER = "63"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 50, 65, step=10, minor=1, labels=(50, 56, 60), unknown=(63,), jumps=((56, 60, "+4"), (60, 63, "+3")), mark=56)
    return picture
