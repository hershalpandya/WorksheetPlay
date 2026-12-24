"""Calcul 1 : sur les doigts, question 11a."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 4 and 2 raised fingers."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (4, 2))
    return picture
