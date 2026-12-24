"""Calcul 2 : sur la droite des nombres, question 3e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 9, 5 small unlabelled arcs, one per unit, from 9 to 4; the mark at 4 reads ?."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(4,), jumps=((9, 8), (8, 7), (7, 6), (6, 5), (5, 4),), mark=9)
    return picture
