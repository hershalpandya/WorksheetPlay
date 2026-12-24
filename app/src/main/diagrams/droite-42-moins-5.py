"""Calcul 4 : on échange une dizaine, question 11a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line: from 42 a jump of −2 to 40, then −3 to a number written ?."
YEAR = "P2"
ANSWER = "37"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 30, 47, step=10, minor=1, labels=(30, 40, 42), unknown=(37,), jumps=((42, 40, "−2"), (40, 37, "−3")), mark=42)
    return picture
