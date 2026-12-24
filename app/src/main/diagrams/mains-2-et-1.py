"""Calcul 1 : sur les doigts, question 5d."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 2 and 1 raised fingers."
YEAR = "P1"
ANSWER = "2 + 1"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (2, 1))
    return picture
