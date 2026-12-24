"""Calcul 1 : sur les doigts, question 9d."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 9 raised fingers, 6 of them crossed out."
YEAR = "P1"
ANSWER = "9 − 6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 9, taken=6)
    return picture
