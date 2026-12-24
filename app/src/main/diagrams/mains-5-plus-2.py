"""Calcul 1 : sur les doigts, question 2b."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 5 and 2 raised fingers, a plus sign between them."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=True))
    hands(picture, (5, 2), sign="+")
    return picture
