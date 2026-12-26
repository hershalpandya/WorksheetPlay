"""Les nombres 2 : chacun à sa place, question 4b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 18, 19, ?. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "20"


def draw() -> Picture:
    picture = Picture(490)
    table(picture, 50, 285, (("18", "19", "?"),), width=130, height=150)
    return picture
