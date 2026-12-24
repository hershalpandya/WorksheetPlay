"""Calcul 2 : sur la droite des nombres, question 7a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 8, 2 small unlabelled arcs, one per unit, from 8 to 10, then one arc from 10 to 13 labelled ?."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((8, 9), (9, 10), (10, 13, '?'),), mark=8)
    return picture
