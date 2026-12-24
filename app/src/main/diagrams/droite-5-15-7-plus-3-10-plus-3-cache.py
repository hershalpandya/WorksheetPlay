"""Calcul 2 : sur la droite des nombres, question 8b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 7, small unlabelled arcs, one per unit: 3 from 7 to 10, then 3 from 10 to 13; the mark at 13 reads ?."
YEAR = "P1"
ANSWER = "13"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(13,), jumps=((7, 8), (8, 9), (9, 10), (10, 11), (11, 12), (12, 13),), mark=7)
    return picture
