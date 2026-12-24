"""Calcul 1 : sur les doigts, question 8e."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 8 raised fingers, 3 of them crossed out."
YEAR = "P1"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 8, taken=3)
    return picture
