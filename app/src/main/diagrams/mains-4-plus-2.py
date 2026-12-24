"""Calcul 1 : sur les doigts, question 1c."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 4 and 2 raised fingers, a plus sign between them."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=True))
    hands(picture, (4, 2), sign="+")
    return picture
