"""Les nombres 6 : les suites, question 10b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of numbers of one sequence with one cell written ?. Which number goes there?"
YEAR = "P3"
ANSWER = "28"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 50, 285, (("16", "20", "24", "?"),), width=130, height=150)
    return picture
