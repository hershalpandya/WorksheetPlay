"""Calcul 1 : sur les doigts, question 1a."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 4 and 1 raised fingers, a plus sign between them."
YEAR = "P1"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=True))
    hands(picture, (4, 1), sign="+")
    return picture
