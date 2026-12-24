"""Calcul 2 : sur la droite des nombres, question 1a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 4, 3 small unlabelled arcs, one per unit, from 4 to 7; the mark at 7 reads ?."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, unknown=(7,), jumps=((4, 5), (5, 6), (6, 7),), mark=4)
    return picture
