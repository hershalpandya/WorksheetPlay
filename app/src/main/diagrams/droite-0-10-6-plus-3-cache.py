"""Calcul 2 : sur la droite des nombres, question 1e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 6, 3 small unlabelled arcs, one per unit, from 6 to 9; the mark at 9 reads ?."
YEAR = "P1"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(9,), jumps=((6, 7), (7, 8), (8, 9),), mark=6)
    return picture
