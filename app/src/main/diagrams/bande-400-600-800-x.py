"""Les nombres 6 : les suites, question 7d."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of numbers of one sequence with one cell written ?. Which number goes there?"
YEAR = "P3"
ANSWER = "1000"


def draw() -> Picture:
    picture = Picture(980)
    table(picture, 50, 285, (("400", "600", "800", "?"),), width=220, height=150)
    return picture
