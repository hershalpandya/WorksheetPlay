"""Calcul 2 : sur la droite des nombres, question 5c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 1, a jump from 1 to 5 labelled ?."
YEAR = "P1"
ANSWER = "+4"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, jumps=((1, 5, '?'),), mark=1)
    return picture
