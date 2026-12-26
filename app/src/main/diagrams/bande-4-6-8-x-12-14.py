"""Les nombres 2 : chacun à sa place, question 11a."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 4, 6, 8, ?, 12, 14. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "10"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("4", "6", "8", "?", "12", "14"),), width=130, height=150)
    return picture
