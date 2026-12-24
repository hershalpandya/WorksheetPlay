"""Calcul 1 : sur les doigts, question 4c."""

from clay import Picture
from diagram_shapes import hands

ASKS = "One hand with 1 raised fingers, then a plus sign and the written number 8."
YEAR = "P1"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(1150)
    hands(picture, (1,), cx=290)
    picture.label(850, picture.height / 2 + 50, "+ 8", size=250)
    return picture
