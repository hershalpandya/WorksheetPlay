"""Calcul 2 : sur la droite des nombres, question 2d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 7."
YEAR = "P1"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, mark=7)
    return picture
