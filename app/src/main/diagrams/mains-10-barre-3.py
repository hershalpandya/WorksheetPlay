"""Calcul 1 : sur les doigts, question 8d."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 10 raised fingers, 3 of them crossed out."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 10, taken=3)
    return picture
