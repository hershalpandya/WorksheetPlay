"""Calcul 4 : on échange une dizaine, question 6d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 48 a jump of +2 to 50, then +2 to a number written ?."
YEAR = "P2"
ANSWER = "52"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 45, 60, step=10, minor=1, labels=(45, 48, 50), unknown=(52,), jumps=((48, 50, "+2"), (50, 52, "+2")), mark=48)
    return picture
