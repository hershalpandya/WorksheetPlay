"""Calcul 2 : sur la droite des nombres, question 1b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 3, 5 small unlabelled arcs, one per unit, from 3 to 8; the mark at 8 reads ?."
YEAR = "P1"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(8,), jumps=((3, 4), (4, 5), (5, 6), (6, 7), (7, 8),), mark=3)
    return picture
