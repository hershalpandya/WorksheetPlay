"""Calcul 1 : sur les doigts, question 9c."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 7 raised fingers, 5 of them crossed out."
YEAR = "P1"
ANSWER = "7 − 5"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 7, taken=5)
    return picture
