"""Calcul 3 : dizaines et unités, question 5c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A tens and units table: 3 under D and 6 under U."
YEAR = "P2"
ANSWER = "30"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 130, 190, (("D", "U"), ("3", "6")), width=180, height=150)
    return picture
