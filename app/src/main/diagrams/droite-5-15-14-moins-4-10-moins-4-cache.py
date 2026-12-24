"""Calcul 2 : sur la droite des nombres, question 10e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 14, small unlabelled arcs, one per unit: 4 from 14 to 10, then 4 from 10 to 6; the mark at 6 reads ?."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(6,), jumps=((14, 13), (13, 12), (12, 11), (11, 10), (10, 9), (9, 8), (8, 7), (7, 6),), mark=14)
    return picture
