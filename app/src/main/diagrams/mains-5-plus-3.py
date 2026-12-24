"""Calcul 1 : sur les doigts, question 2c."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 5 and 3 raised fingers, a plus sign between them."
YEAR = "P1"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=True))
    hands(picture, (5, 3), sign="+")
    return picture
