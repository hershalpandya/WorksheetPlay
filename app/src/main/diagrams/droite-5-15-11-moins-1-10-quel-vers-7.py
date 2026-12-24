"""Calcul 2 : sur la droite des nombres, question 9d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 11, 1 small unlabelled arc from 11 to 10, then one arc from 10 to 7 labelled ?."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((11, 10), (10, 7, '?'),), mark=11)
    return picture
