"""Les nombres 1 : plus petit, plus grand, question 8c."""

from clay import Picture
from diagram_shapes import table

ASKS = "Which sign goes in the empty cell between 20 and 15."
YEAR = "P1"
ANSWER = ">"


def draw() -> Picture:
    picture = Picture(490)
    table(picture, 50, 285, (("20", "?", "15"),), width=130, height=150)
    return picture
