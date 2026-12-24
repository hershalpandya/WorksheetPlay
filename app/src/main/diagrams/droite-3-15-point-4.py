"""Calcul 2 : sur la droite des nombres, question 12c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 3 to 15, a dot on 4."
YEAR = "P1"
ANSWER = "13"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 3, 15, mark=4)
    return picture
