"""Calcul 2 : sur la droite des nombres, question 8c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 9, small unlabelled arcs, one per unit: 1 from 9 to 10, then 2 from 10 to 12; the mark at 12 reads ?."
YEAR = "P1"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(12,), jumps=((9, 10), (10, 11), (11, 12),), mark=9)
    return picture
