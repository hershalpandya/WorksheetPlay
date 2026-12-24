"""Calcul 2 : sur la droite des nombres, question 12a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 5 to 15, a dot on 5."
YEAR = "P1"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 5, 15, mark=5)
    return picture
