"""Calcul 3 : dizaines et unités, question 5d."""

from clay import Picture
from diagram_shapes import table

ASKS = "A tens and units table: 9 under D and 5 under U."
YEAR = "P2"
ANSWER = "90"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 130, 190, (("D", "U"), ("9", "5")), width=180, height=150)
    return picture
