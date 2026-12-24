"""Calcul 2 : sur la droite des nombres, question 5a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 3, a jump from 3 to 6 labelled ?."
YEAR = "P1"
ANSWER = "+3"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, jumps=((3, 6, '?'),), mark=3)
    return picture
