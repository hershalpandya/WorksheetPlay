"""Les nombres 1 : plus petit, plus grand, question 4a."""

from clay import Picture
from diagram_shapes import table

ASKS = "The empty cells before 6 are where the smaller numbers stand."
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("?", "?", "?", "?", "?", "6"),), width=130, height=150)
    return picture
