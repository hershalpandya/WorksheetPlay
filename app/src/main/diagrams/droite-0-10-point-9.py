"""Calcul 2 : sur la droite des nombres, question 4b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 9."
YEAR = "P1"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, mark=9)
    return picture
