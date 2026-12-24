"""Calcul 2 : sur la droite des nombres, question 5d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 9, a jump from 9 to 3 labelled ?."
YEAR = "P1"
ANSWER = "−6"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, jumps=((9, 3, '?'),), mark=9)
    return picture
