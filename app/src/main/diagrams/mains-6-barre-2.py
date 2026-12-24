"""Calcul 1 : sur les doigts, question 12a."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 6 raised fingers, 2 of them crossed out."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 6, taken=2)
    return picture
