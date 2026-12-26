"""Les nombres 6 : les suites, question 4e."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of numbers of one sequence with one cell written ?. Which number goes there?"
YEAR = "P3"
ANSWER = "370"


def draw() -> Picture:
    picture = Picture(980)
    table(picture, 50, 285, (("310", "330", "350", "?"),), width=220, height=150)
    return picture
