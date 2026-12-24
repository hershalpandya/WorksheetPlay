"""Calcul 1 : sur les doigts, question 8a."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 7 raised fingers, 3 of them crossed out."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 7, taken=3)
    return picture
