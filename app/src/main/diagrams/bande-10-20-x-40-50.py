"""Les nombres 4 : pair ou impair, question 10a."""

from clay import Picture
from diagram_shapes import table

ASKS = "The numbers on a strip counted by 10, with one cell hidden."
YEAR = "P2"
ANSWER = "30"


def draw() -> Picture:
    picture = Picture(750)
    table(picture, 50, 285, (("10", "20", "?", "40", "50"),), width=130, height=150)
    return picture
