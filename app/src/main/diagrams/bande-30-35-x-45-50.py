"""Les nombres 4 : pair ou impair, question 9e."""

from clay import Picture
from diagram_shapes import table

ASKS = "The numbers on a strip counted by 5, with one cell hidden."
YEAR = "P2"
ANSWER = "40"


def draw() -> Picture:
    picture = Picture(750)
    table(picture, 50, 285, (("30", "35", "?", "45", "50"),), width=130, height=150)
    return picture
