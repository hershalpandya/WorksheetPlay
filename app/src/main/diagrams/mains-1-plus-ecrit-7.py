"""Calcul 1 : sur les doigts, question 4b."""

from clay import Picture
from diagram_shapes import hands

ASKS = "One hand with 1 raised fingers, then a plus sign and the written number 7."
YEAR = "P1"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(1150)
    hands(picture, (1,), cx=290)
    picture.label(850, picture.height / 2 + 50, "+ 7", size=250)
    return picture
