"""Calcul 2 : sur la droite des nombres, question 9a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 13, 3 small unlabelled arcs, one per unit, from 13 to 10, then one arc from 10 to 8 labelled ?."
YEAR = "P1"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, jumps=((13, 12), (12, 11), (11, 10), (10, 8, '?'),), mark=13)
    return picture
