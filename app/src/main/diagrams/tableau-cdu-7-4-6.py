"""Calcul 5 : les centaines, question 5e."""

from clay import Picture
from diagram_shapes import table

ASKS = "A place-value table C, D, U reading 7, 4, 6."
YEAR = "P3"
ANSWER = "40"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 40, 220, (("C", "D", "U"), ("7", "4", "6")), width=180, height=140)
    return picture
