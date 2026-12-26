"""Les nombres 2 : chacun à sa place, question 11c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 10, 12, 14, ?, 18, 20. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "16"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("10", "12", "14", "?", "18", "20"),), width=130, height=150)
    return picture
