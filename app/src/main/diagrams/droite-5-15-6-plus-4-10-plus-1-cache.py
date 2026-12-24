"""Calcul 2 : sur la droite des nombres, question 8d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 6, small unlabelled arcs, one per unit: 4 from 6 to 10, then 1 from 10 to 11; the mark at 11 reads ?."
YEAR = "P1"
ANSWER = "11"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(11,), jumps=((6, 7), (7, 8), (8, 9), (9, 10), (10, 11),), mark=6)
    return picture
