"""Les nombres 1 : plus petit, plus grand, question 4b."""

from clay import Picture
from diagram_shapes import table

ASKS = "The empty cells before 5 are where the smaller numbers stand."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(750)
    table(picture, 50, 285, (("?", "?", "?", "?", "5"),), width=130, height=150)
    return picture
