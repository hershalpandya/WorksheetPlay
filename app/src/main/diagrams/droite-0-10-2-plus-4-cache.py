"""Calcul 2 : sur la droite des nombres, question 1d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 2, 4 small unlabelled arcs, one per unit, from 2 to 6; the mark at 6 reads ?."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(6,), jumps=((2, 3), (3, 4), (4, 5), (5, 6),), mark=2)
    return picture
