"""Calcul 3 : dizaines et unités, question 5a."""

from clay import Picture
from diagram_shapes import table

ASKS = "A tens and units table: 5 under D and 2 under U."
YEAR = "P2"
ANSWER = "50"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 130, 190, (("D", "U"), ("5", "2")), width=180, height=150)
    return picture
