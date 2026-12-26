"""Les nombres 5 : jusqu’à 1000, question 5a."""

from clay import Picture
from diagram_shapes import table

ASKS = "Which sign goes between 347 and 374?"
YEAR = "P3"
ANSWER = "<"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 275, (("347", "?", "374"),), width=190, height=170)
    return picture
