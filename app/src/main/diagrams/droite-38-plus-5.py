"""Calcul 4 : on échange une dizaine, question 6a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 38 a jump of +2 to 40, then +3 to a number written ?."
YEAR = "P2"
ANSWER = "43"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 35, 50, step=10, minor=1, labels=(35, 38, 40), unknown=(43,), jumps=((38, 40, "+2"), (40, 43, "+3")), mark=38)
    return picture
