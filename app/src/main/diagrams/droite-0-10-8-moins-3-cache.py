"""Calcul 2 : sur la droite des nombres, question 3b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 8, 3 small unlabelled arcs, one per unit, from 8 to 5; the mark at 5 reads ?."
YEAR = "P1"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(5,), jumps=((8, 7), (7, 6), (6, 5),), mark=8)
    return picture
