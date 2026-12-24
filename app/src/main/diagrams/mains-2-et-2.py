"""Calcul 1 : sur les doigts, question 5b."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 2 and 2 raised fingers."
YEAR = "P1"
ANSWER = "2 + 2"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (2, 2))
    return picture
