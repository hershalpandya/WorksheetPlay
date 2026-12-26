"""Les nombres 2 : chacun à sa place, question 4c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 9, 10, ?. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "11"


def draw() -> Picture:
    picture = Picture(490)
    table(picture, 50, 285, (("9", "10", "?"),), width=130, height=150)
    return picture
