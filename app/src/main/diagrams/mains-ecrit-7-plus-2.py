"""Calcul 1 : sur les doigts, question 3b."""

from clay import Picture
from diagram_shapes import hands

ASKS = "The written number 7 and a plus sign, then one hand with 2 raised fingers."
YEAR = "P1"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(1150)
    picture.label(290, picture.height / 2 + 50, "7 +", size=250)
    hands(picture, (2,), cx=800)
    return picture
