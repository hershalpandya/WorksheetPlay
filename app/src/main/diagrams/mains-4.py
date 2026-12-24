"""Calcul 1 : sur les doigts, question 6e."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 4 raised fingers in all, the others folded."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 4)
    return picture
