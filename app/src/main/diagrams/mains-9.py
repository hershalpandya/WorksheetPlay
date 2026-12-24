"""Calcul 1 : sur les doigts, question 6d."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 9 raised fingers in all, the others folded."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 9)
    return picture
