"""Les nombres 4 : pair ou impair, question 8d."""

from clay import Picture
from diagram_shapes import table

ASKS = "The numbers on a strip counted by 2, with one cell hidden."
YEAR = "P2"
ANSWER = "16"


def draw() -> Picture:
    picture = Picture(750)
    table(picture, 50, 285, (("10", "12", "14", "?", "18"),), width=130, height=150)
    return picture
