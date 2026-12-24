"""One number on two hands, as five and some more."""

from clay import Picture
from diagram_shapes import hands, hands_width

ASKS = "Two hands: all 5 fingers of one and 2 of the other. Which number do they show?"
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(hands_width(2, sign=False))
    hands(picture, 7)
    return picture
