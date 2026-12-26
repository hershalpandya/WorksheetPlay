"""Les nombres 1 : plus petit, plus grand, question 4c."""

from clay import Picture
from diagram_shapes import table

ASKS = "The empty cells before 7 are where the smaller numbers stand."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(1010)
    table(picture, 50, 285, (("?", "?", "?", "?", "?", "?", "7"),), width=130, height=150)
    return picture
