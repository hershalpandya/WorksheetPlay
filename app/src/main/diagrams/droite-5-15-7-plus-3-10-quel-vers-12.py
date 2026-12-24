"""Calcul 2 : sur la droite des nombres, question 7b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 7, 3 small unlabelled arcs, one per unit, from 7 to 10, then one arc from 10 to 12 labelled ?."
YEAR = "P1"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((7, 8), (8, 9), (9, 10), (10, 12, '?'),), mark=7)
    return picture
