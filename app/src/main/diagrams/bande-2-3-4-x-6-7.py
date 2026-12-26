"""Les nombres 2 : chacun à sa place, question 1a."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 2, 3, 4, ?, 6, 7. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("2", "3", "4", "?", "6", "7"),), width=130, height=150)
    return picture
