"""Calcul 1 : sur les doigts, question 11b."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 3 and 4 raised fingers."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (3, 4))
    return picture
