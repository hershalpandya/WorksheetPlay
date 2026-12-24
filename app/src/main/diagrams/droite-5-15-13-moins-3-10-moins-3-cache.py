"""Calcul 2 : sur la droite des nombres, question 10b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 13, small unlabelled arcs, one per unit: 3 from 13 to 10, then 3 from 10 to 7; the mark at 7 reads ?."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, unknown=(7,), jumps=((13, 12), (12, 11), (11, 10), (10, 9), (9, 8), (8, 7),), mark=13)
    return picture
