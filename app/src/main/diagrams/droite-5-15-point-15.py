"""Calcul 2 : sur la droite des nombres, question 12d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 15."
YEAR = "P1"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, mark=15)
    return picture
