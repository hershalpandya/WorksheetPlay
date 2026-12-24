"""Calcul 1 : sur les doigts, question 9e."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 10 raised fingers, 6 of them crossed out."
YEAR = "P1"
ANSWER = "10 − 6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 10, taken=6)
    return picture
