"""Calcul 4 : on échange une dizaine, question 11e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 76 a jump of −6 to 70, then −3 to a number written ?."
YEAR = "P2"
ANSWER = "67"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 60, 77, step=10, minor=1, labels=(60, 70, 76), unknown=(67,), jumps=((76, 70, "−6"), (70, 67, "−3")), mark=76)
    return picture
