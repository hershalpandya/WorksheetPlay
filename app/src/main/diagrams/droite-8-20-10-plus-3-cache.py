"""Calcul 2 : sur la droite des nombres, question 6a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 8 to 20, a dot on 10, 3 small unlabelled arcs, one per unit, from 10 to 13; the mark at 13 reads ?."
YEAR = "P1"
ANSWER = "13"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 8, 20, unknown=(13,), jumps=((10, 11), (11, 12), (12, 13),), mark=10)
    return picture
