"""Calcul 2 : sur la droite des nombres, question 8e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 8, small unlabelled arcs, one per unit: 2 from 8 to 10, then 5 from 10 to 15; the mark at 15 reads ?."
YEAR = "P1"
ANSWER = "15"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(15,), jumps=((8, 9), (9, 10), (10, 11), (11, 12), (12, 13), (13, 14), (14, 15),), mark=8)
    return picture
