"""Calcul 4 : on échange une dizaine, question 6e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 75 a jump of +5 to 80, then +3 to a number written ?."
YEAR = "P2"
ANSWER = "83"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 70, 85, step=10, minor=1, labels=(70, 75, 80), unknown=(83,), jumps=((75, 80, "+5"), (80, 83, "+3")), mark=75)
    return picture
