"""Calcul 5 : les centaines, question 5d."""

from clay import Picture
from diagram_shapes import table

ASKS = "A place-value table C, D, U reading 9, 3, 5."
YEAR = "P3"
ANSWER = "30"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 40, 220, (("C", "D", "U"), ("9", "3", "5")), width=180, height=140)
    return picture
