"""Calcul 1 : sur les doigts, question 3e."""

from clay import Picture
from diagram_shapes import hands

ASKS = "The written number 8 and a plus sign, then one hand with 2 raised fingers."
YEAR = "P1"
ANSWER = "10"


def draw() -> Picture:
    picture = Picture(1150)
    picture.label(290, picture.height / 2 + 50, "8 +", size=250)
    hands(picture, (2,), cx=800)
    return picture
