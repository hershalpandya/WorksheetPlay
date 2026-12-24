"""Calcul 1 : sur les doigts, question 3a."""

from clay import Picture
from diagram_shapes import hands

ASKS = "The written number 6 and a plus sign, then one hand with 2 raised fingers."
YEAR = "P1"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(1150)
    picture.label(290, picture.height / 2 + 50, "6 +", size=250)
    hands(picture, (2,), cx=800)
    return picture
