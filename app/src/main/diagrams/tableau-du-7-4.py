"""Calcul 3 : dizaines et unités, question 5b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A tens and units table: 7 under D and 4 under U."
YEAR = "P2"
ANSWER = "70"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 130, 190, (("D", "U"), ("7", "4")), width=180, height=150)
    return picture
