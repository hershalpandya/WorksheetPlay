"""Calcul 2 : sur la droite des nombres, question 6d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 8 to 20, a dot on 10, 6 small unlabelled arcs, one per unit, from 10 to 16; the mark at 16 reads ?."
YEAR = "P1"
ANSWER = "16"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 8, 20, unknown=(16,), jumps=((10, 11), (11, 12), (12, 13), (13, 14), (14, 15), (15, 16),), mark=10)
    return picture
