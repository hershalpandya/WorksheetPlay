"""Calcul 5 : les centaines, question 5c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A place-value table C, D, U reading 2, 7, 4."
YEAR = "P3"
ANSWER = "70"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 40, 220, (("C", "D", "U"), ("2", "7", "4")), width=180, height=140)
    return picture
