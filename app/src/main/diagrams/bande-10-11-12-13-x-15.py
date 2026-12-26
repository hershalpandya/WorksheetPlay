"""Les nombres 2 : chacun à sa place, question 2c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 10, 11, 12, 13, ?, 15. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "14"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("10", "11", "12", "13", "?", "15"),), width=130, height=150)
    return picture
