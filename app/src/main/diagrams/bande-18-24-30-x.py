"""Les nombres 6 : les suites, question 10c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of numbers of one sequence with one cell written ?. Which number goes there?"
YEAR = "P3"
ANSWER = "36"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 50, 285, (("18", "24", "30", "?"),), width=130, height=150)
    return picture
