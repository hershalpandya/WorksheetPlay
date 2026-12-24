"""Calcul 1 : sur les doigts, question 9b."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 8 raised fingers, 4 of them crossed out."
YEAR = "P1"
ANSWER = "8 − 4"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 8, taken=4)
    return picture
