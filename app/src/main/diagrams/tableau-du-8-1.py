"""Calcul 3 : dizaines et unités, question 5e."""

from clay import Picture
from diagram_shapes import table

ASKS = "A tens and units table: 8 under D and 1 under U."
YEAR = "P2"
ANSWER = "80"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 130, 190, (("D", "U"), ("8", "1")), width=180, height=150)
    return picture
