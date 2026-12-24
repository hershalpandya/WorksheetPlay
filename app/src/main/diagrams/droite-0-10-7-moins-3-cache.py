"""Calcul 2 : sur la droite des nombres, question 3d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 7, 3 small unlabelled arcs, one per unit, from 7 to 4; the mark at 4 reads ?."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(4,), jumps=((7, 6), (6, 5), (5, 4),), mark=7)
    return picture
