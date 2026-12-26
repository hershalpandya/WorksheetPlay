"""Les nombres 2 : chacun à sa place, question 1c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 1, 2, ?, 4, 5, 6. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("1", "2", "?", "4", "5", "6"),), width=130, height=150)
    return picture
