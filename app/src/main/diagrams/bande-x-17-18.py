"""Les nombres 2 : chacun à sa place, question 3b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading ?, 17, 18. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "16"


def draw() -> Picture:
    picture = Picture(490)
    table(picture, 50, 285, (("?", "17", "18"),), width=130, height=150)
    return picture
