"""Calcul 2 : sur la droite des nombres, question 10c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 15, small unlabelled arcs, one per unit: 5 from 15 to 10, then 2 from 10 to 8; the mark at 8 reads ?."
YEAR = "P1"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(8,), jumps=((15, 14), (14, 13), (13, 12), (12, 11), (11, 10), (10, 9), (9, 8),), mark=15)
    return picture
