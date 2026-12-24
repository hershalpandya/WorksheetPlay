"""Calcul 2 : sur la droite des nombres, question 9c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 12, 2 small unlabelled arcs, one per unit, from 12 to 10, then one arc from 10 to 7 labelled ?."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((12, 11), (11, 10), (10, 7, '?'),), mark=12)
    return picture
