"""Les nombres 2 : chacun à sa place, question 2b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A strip of number cells reading 14, 15, 16, ?, 18, 19. Which number is hidden in the ? cell?"
YEAR = "P1"
ANSWER = "17"


def draw() -> Picture:
    picture = Picture(880)
    table(picture, 50, 285, (("14", "15", "16", "?", "18", "19"),), width=130, height=150)
    return picture
