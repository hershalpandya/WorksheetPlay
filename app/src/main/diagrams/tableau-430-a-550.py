"""Les nombres 5 : jusqu’à 1000, question 8a."""

from clay import Picture
from diagram_shapes import table

ASKS = "Chart by tens (rows add 10, columns add 100). Which number is in the ? cell?"
YEAR = "P3"
ANSWER = "540"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("430", "440", "450"), ("530", "?", "550")), width=190, height=170)
    return picture
