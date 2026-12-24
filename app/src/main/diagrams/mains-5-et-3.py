"""Calcul 1 : sur les doigts, question 11c."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 5 and 3 raised fingers."
YEAR = "P1"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (5, 3))
    return picture
