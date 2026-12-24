"""Calcul 1 : sur les doigts, question 1e."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: 4 and 3 raised fingers, a plus sign between them."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=True))
    hands(picture, (4, 3), sign="+")
    return picture
