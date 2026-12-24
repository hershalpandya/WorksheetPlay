"""Calcul 1 : sur les doigts, question 5a."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 4 and 4 raised fingers."
YEAR = "P1"
ANSWER = "4 + 4"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, (4, 4))
    return picture
