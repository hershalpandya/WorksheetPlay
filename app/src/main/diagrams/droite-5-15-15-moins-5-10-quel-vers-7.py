"""Calcul 2 : sur la droite des nombres, question 9e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 15, 5 small unlabelled arcs, one per unit, from 15 to 10, then one arc from 10 to 7 labelled ?."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((15, 14), (14, 13), (13, 12), (12, 11), (11, 10), (10, 7, '?'),), mark=15)
    return picture
