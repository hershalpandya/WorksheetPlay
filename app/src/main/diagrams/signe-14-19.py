"""Les nombres 1 : plus petit, plus grand, question 8a."""

from clay import Picture
from diagram_shapes import table

ASKS = "Which sign goes in the empty cell between 14 and 19."
YEAR = "P1"
ANSWER = "<"


def draw() -> Picture:
    picture = Picture(490)
    table(picture, 50, 285, (("14", "?", "19"),), width=130, height=150)
    return picture
