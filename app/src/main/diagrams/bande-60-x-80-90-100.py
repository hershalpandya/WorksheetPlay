"""Les nombres 4 : pair ou impair, question 10e."""

from clay import Picture
from diagram_shapes import table

ASKS = "The numbers on a strip counted by 10, with one cell hidden."
YEAR = "P2"
ANSWER = "70"


def draw() -> Picture:
    picture = Picture(900)
    table(picture, 50, 285, (("60", "?", "80", "90", "100"),), width=160, height=150)
    return picture
