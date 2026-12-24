"""Calcul 2 : sur la droite des nombres, question 6e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 8 to 20, a dot on 10, 7 small unlabelled arcs, one per unit, from 10 to 17; the mark at 17 reads ?."
YEAR = "P1"
ANSWER = "17"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 8, 20, unknown=(17,), jumps=((10, 11), (11, 12), (12, 13), (13, 14), (14, 15), (15, 16), (16, 17),), mark=10)
    return picture
