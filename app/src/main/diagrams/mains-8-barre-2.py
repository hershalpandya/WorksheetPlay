"""Calcul 1 : sur les doigts, question 8b."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 8 raised fingers, 2 of them crossed out."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 8, taken=2)
    return picture
