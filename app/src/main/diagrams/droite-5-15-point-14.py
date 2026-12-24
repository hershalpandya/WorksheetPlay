"""Calcul 2 : sur la droite des nombres, question 12b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 14."
YEAR = "P1"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, mark=14)
    return picture
