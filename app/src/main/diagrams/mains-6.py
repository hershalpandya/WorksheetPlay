"""Calcul 1 : sur les doigts, question 6b."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands with 6 raised fingers in all, the others folded."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 6)
    return picture
