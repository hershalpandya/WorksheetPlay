"""Calcul 5 : les centaines, question 5a."""

from clay import Picture
from diagram_shapes import table

ASKS = "A place-value table C, D, U reading 5, 8, 2."
YEAR = "P3"
ANSWER = "80"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 40, 220, (("C", "D", "U"), ("5", "8", "2")), width=180, height=140)
    return picture
