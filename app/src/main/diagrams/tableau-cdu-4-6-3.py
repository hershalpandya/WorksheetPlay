"""Calcul 5 : les centaines, question 5b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A place-value table C, D, U reading 4, 6, 3."
YEAR = "P3"
ANSWER = "60"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 40, 220, (("C", "D", "U"), ("4", "6", "3")), width=180, height=140)
    return picture
