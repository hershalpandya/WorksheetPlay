"""Calcul 1 : sur les doigts, question 5e."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 4 and 1 raised fingers."
YEAR = "P1"
ANSWER = "4 + 1"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (4, 1))
    return picture
