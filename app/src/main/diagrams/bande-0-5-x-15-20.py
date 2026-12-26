"""Les nombres 2 : chacun à sa place, question 12a."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 0, 5, ?, 15, 20. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "10"


def draw() -> Picture:
    picture = Picture(750)
    table(picture, 50, 285, (("0", "5", "?", "15", "20"),), width=130, height=150)
    return picture
