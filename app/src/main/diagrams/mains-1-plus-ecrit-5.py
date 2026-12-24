"""Calcul 1 : sur les doigts, question 4e."""

from clay import Picture
from diagram_shapes import hands

ASKS = "One hand with 1 raised fingers, then a plus sign and the written number 5."
YEAR = "P1"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(1150)
    hands(picture, (1,), cx=290)
    picture.label(850, picture.height / 2 + 50, "+ 5", size=250)
    return picture
