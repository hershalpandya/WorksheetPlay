"""Calcul 2 : sur la droite des nombres, question 3c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 10, 4 small unlabelled arcs, one per unit, from 10 to 6; the mark at 6 reads ?."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(6,), jumps=((10, 9), (9, 8), (8, 7), (7, 6),), mark=10)
    return picture
