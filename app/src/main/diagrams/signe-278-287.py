"""Les nombres 5 : jusqu’à 1000, question 5e."""

from clay import Picture
from diagram_shapes import table

ASKS = "Which sign goes between 278 and 287?"
YEAR = "P3"
ANSWER = "<"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 275, (("278", "?", "287"),), width=190, height=170)
    return picture
