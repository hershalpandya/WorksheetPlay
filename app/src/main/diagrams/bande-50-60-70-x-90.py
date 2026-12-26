"""Les nombres 4 : pair ou impair, question 10d."""

from clay import Picture
from diagram_shapes import table

ASKS = "The numbers on a strip counted by 10, with one cell hidden."
YEAR = "P2"
ANSWER = "80"


def draw() -> Picture:
    picture = Picture(750)
    table(picture, 50, 285, (("50", "60", "70", "?", "90"),), width=130, height=150)
    return picture
