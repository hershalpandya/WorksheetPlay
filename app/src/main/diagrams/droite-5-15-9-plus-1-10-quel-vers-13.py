"""Calcul 2 : sur la droite des nombres, question 7c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 9, 1 small unlabelled arc from 9 to 10, then one arc from 10 to 13 labelled ?."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((9, 10), (10, 13, '?'),), mark=9)
    return picture
