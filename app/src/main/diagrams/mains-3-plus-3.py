"""Calcul 1 : sur les doigts, question 1d."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 3 and 3 raised fingers, a plus sign between them."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=True))
    hands(picture, (3, 3), sign="+")
    return picture
