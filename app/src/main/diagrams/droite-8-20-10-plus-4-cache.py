"""Calcul 2 : sur la droite des nombres, question 6b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 8 to 20, a dot on 10, 4 small unlabelled arcs, one per unit, from 10 to 14; the mark at 14 reads ?."
YEAR = "P1"
ANSWER = "14"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 8, 20, unknown=(14,), jumps=((10, 11), (11, 12), (12, 13), (13, 14),), mark=10)
    return picture
